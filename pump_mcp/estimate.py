"""Bounded local evaluation of the frozen, piecewise-linear response grid."""
import math

def reject(result,status,why):
    result.update(status=status,applicability='NOT_APPLICABLE')
    result['warnings'].append(why)
    return result

def linear(xs,ys,x):
    if x in xs:return ys[xs.index(x)]
    if len(xs)==1:return ys[0]
    for i in range(1,len(xs)):
        if x<=xs[i]:
            a=(x-xs[i-1])/(xs[i]-xs[i-1])
            return ys[i-1]+a*(ys[i]-ys[i-1])
    raise ValueError('Refusing extrapolation outside registered coordinates')

def prepare_query(args,grid,result):
    """Resolve aliases before lookup. User-supplied modal information can only restrict applicability."""
    fault=args['fault_type']
    args=dict(args)
    numeric=('severity','severity_ratio','ambient_C','synchronous_setting_rad_s','K_total','support_modal_gap_percent')
    # JSON integers can exceed the floating-point range used for interpolation.
    try:
        finite = all(math.isfinite(args[k]) for k in numeric if k in args)
    except OverflowError:
        return None,reject(result,'OUT_OF_RANGE','Coordinate exceeds the floating-point range.')
    if not finite:
        return None,reject(result,'OUT_OF_RANGE','All coordinates must be finite.')
    if 'support_modal_gap_percent' in args and fault!='mounting_fault':
        return None,reject(result,'NOT_APPLICABLE','Modal clearance applies only to mounting_fault.')
    points=grid['operating_points']
    if 'op' in args:
        w,k=points[args['op']]
    else:
        w,k=args['synchronous_setting_rad_s'],args['K_total']
        args['op']=next((op for op,point in points.items() if [w,k]==point),None)
    args.update(synchronous_setting_rad_s=w,K_total=k)
    if fault=='mounting_fault':
        # 1x and 2x increase up to synchronous speed. This is a conservative screen
        # using the lowest archived L3 mode, not a modal solve at a new condition.
        gap=grid['guard_percent']
        upper_2x=w/math.pi
        proxy=100*(grid['reviewed_min_L3_mode_Hz']/upper_2x-1) if upper_2x>0 else -1
        if min(proxy,args.get('support_modal_gap_percent',float('inf')))<gap:
            return None,reject(result,'NOT_APPLICABLE','Support near resonance or insufficient 20% clearance to 1x/2x. No estimate or lookup is returned.')
    if not (240<=w<=300 and 100000<=k<=225000 and 15<=args['ambient_C']<=35):
        return None,reject(result,'OUT_OF_RANGE','Outside the training grid: 240–300 rad/s, K 100000–225000, ambient 15–35 °C.')
    if fault=='healthy':
        args.update(severity=0,severity_ratio=0.)
    else:
        levels=grid['levels'][fault]
        if fault=='bearing_damage' and (args.get('severity',3)!=3 or args.get('severity_ratio',1)!=1):
            return None,reject(result,'NOT_APPLICABLE','Outer-race severity is L3 only. No interpolation or extrapolation of severity.')
        if 'severity_ratio' in args:
            s=args['severity_ratio']
            if not levels[0]<=s<=1:
                return None,reject(result,'OUT_OF_RANGE','Severity outside this fault’s physical L1–L3 training interval.')
            args['severity']=linear(levels,[1,2,3],s)
        else:
            level=args['severity']
            if not 1<=level<=3:
                return None,reject(result,'OUT_OF_RANGE','Only fault levels L1 through L3 are covered.')
            args['severity_ratio']=linear([1,2,3],levels,level)
    return args,None

def weights(points,triangles,w,k):
    for a,b,c in triangles:
        ax,ay=points[a];bx,by=points[b];cx,cy=points[c]
        det=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        wa=((by-cy)*(w-cx)+(cx-bx)*(k-cy))/det
        wb=((cy-ay)*(w-cx)+(ax-cx)*(k-cy))/det
        wc=1-wa-wb
        if min(wa,wb,wc)>=-1e-12:
            return [(a,wa),(b,wb),(c,wc)]
    raise ValueError('No enclosing operating triangle. Extrapolation refused.')

def estimate(args,grid,index,selected,result):
    f=args['fault_type'];temp=args['ambient_C'];s=args['severity_ratio']
    w=args['synchronous_setting_rad_s'];k=args['K_total']
    if args['experiment']!='steady':
        return reject(result,'NOT_APPLICABLE','Coast-down is lookup only. The estimator covers steady operation.')
    if f=='healthy':
        # y = healthy minus itself. Only return heads which actually exist.
        reference=index[(args['model_version'],f,0,'OP05',25,'steady')]
        outputs={}
        for sensor in selected:
            available=[m for m in reference[sensor]['measurements'] if m['formal_feature_ready'] and m['value'] is not None]
            outputs[sensor]=dict(signed_delta=0. if available else None,
                feature_key=available[0]['feature_key'] if len(available)==1 else None,
                unit=available[0]['unit'] if available else None,
                applicable_features=[m['feature_key'] for m in available],
                value_missing_reason=None if available else 'UNAVAILABLE_STEADY_PATH')
        if all(x['signed_delta'] is None for x in outputs.values()):
            return reject(result,'NOT_APPLICABLE','No requested healthy steady change is defined.')
        result.update(status='ESTIMATED',source='interpolation',estimation_method='healthy_zero_anchor',
            applicability='HEALTHY_IDENTITY_ONLY',estimate=dict(fault_type=f,severity_ratio=0.,severity=0,
            op=args['op'],ambient_C=temp,synchronous_setting_rad_s=w,K_total=k,sensors=outputs))
        result['warnings'].append('A healthy change relative to itself is exactly zero for each available head. No absolute reading or detection verdict is estimated.')
        return result
    outer=f=='bearing_damage'
    if outer and temp!=25:
        return reject(result,'NOT_APPLICABLE','Outer-race coverage is limited to 25 °C and L3.')
    levels=grid['levels'][f]
    # The measured domain is a triangle in physical severity and temperature:
    # L1 at 25 °C, L3 at 15 and 35 °C. Never fill its bounding rectangle.
    if s+1e-14<levels[0]+(1-levels[0])*abs(temp-25)/10:
        return reject(result,'OUT_OF_RANGE','Outside joint severity/temperature coverage. L1 and L2 were measured at 25 °C only; 15/35 °C require L3.')
    def lookup(level,op,t):
        return index[(args['model_version'],f,level,op,t,'steady')]
    nodes=[]
    for t in ([25] if outer or temp==25 else [15,25] if temp<25 else [25,35]):
        by_level=[]
        for level in ([3] if outer or t!=25 else [1,2,3]):
            ratio=levels[level-1]
            triangles=grid['triangles'][f'{f}:{t}:{ratio:.15g}']
            ws=weights(grid['operating_points'],triangles,w,k)
            weighted=[(lookup(level,op,t),weight) for op,weight in ws if abs(weight)>1e-15]
            if f=='mounting_fault' and level==3 and any(grid['reviewed_support_L3_gap_percent'].get(row['case_id'],0)<grid['guard_percent'] for row,_ in weighted):
                return reject(result,'NOT_APPLICABLE','An enclosing support node lacks the required clearance to 1x/2x.')
            by_level.append((ratio,weighted))
        nodes.append((t,by_level))
    outputs={}
    for sensor in selected:
        ref=lookup(3,'OP05',25)[sensor]
        m0=ref['measurements'][0]
        out=dict(signed_delta=None,feature_key=m0['feature_key'],unit=m0['unit'],value_missing_reason=None)
        outputs[sensor]=out
        if sensor=='coast_down_time' or ref['coverage'] not in ('直接输出','可推导') or ref['path_status']!='接通':
            out['value_missing_reason']='COAST_REQUIRES_SEPARATE_EXPERIMENT' if sensor=='coast_down_time' else 'NO_MODELED_PATH'
            continue
        values=[]
        for t,by_level in nodes:
            ratios=[0.];changes=[0.]
            for ratio,group in by_level:
                vals=[]
                for row,weight in group:
                    m=row[sensor]['measurements'][0]
                    if row['status']!='COMPLETE' or m['signed_delta'] is None or (m['unit'],m['feature_key'])!=(m0['unit'],m0['feature_key']):
                        return reject(result,'NOT_APPLICABLE','Missing or incompatible supporting measurement. No imputation.')
                    vals.append(weight*m['signed_delta'])
                ratios.append(ratio);changes.append(sum(vals))
            values.append(linear(ratios,changes,s))
        out['signed_delta']=linear([t for t,_ in nodes],values,temp)
    if all(out['signed_delta'] is None for out in outputs.values()):
        return reject(result,'NOT_APPLICABLE','None of the requested sensor paths has a modeled steady change.')
    result.update(status='ESTIMATED',source='interpolation',estimation_method=grid['method'],applicability='IN_DOMAIN_ESTIMATE',
        estimate=dict(fault_type=f,severity_ratio=s,severity=args['severity'],op=args['op'],ambient_C=temp,
            synchronous_setting_rad_s=w,K_total=k,sensors=outputs))
    result['warnings'].append('Estimated signed changes only. No simulated case, absolute reading, instrument threshold, verdict or approximation bound. The result describes v1.10, not a validated real pump.')
    if temp!=25:result['warnings'].append('Only L3 has environmental data. Intermediate temperatures are interpolated, not independently validated.')
    if f=='mounting_fault':result['warnings'].append('Support screen uses the lowest reviewed v1.10 L3 mode and synchronous 2x. A new modal clearance is not measured. Exclude any known near-resonance application.')
    if outer:result['warnings'].append('Outer-race L3 at 25 °C only. No severity generalization. No BPFO three-component verdict.')
    return result
