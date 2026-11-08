function tr=qs_integrate(rhs,z,duration,saveStep,maxStep,tol,coast,fraction,relTol)
% RK4 with step doubling; inadmissible stages trigger bisection of the step.
% Negative trial Q is evaluated at the contact boundary solely to locate the
% first Q=0 event. Never commit a reverse-flow state to the public trajectory.
if nargin<9,relTol=1e-9;end
t=0;closed=false;lastZ=z(:);lastClosed=false;h=maxStep;z=z(:);target=fraction*z(1);t5=NaN;valve=NaN;
grid=unique([0:saveStep:duration,duration]);g=2;
[~,detail]=rhs(z,false);saved={};times=[];states=[];mesh=[];status='SUCCESS';reason='COMPLETE';
if detail.valid,savePoint();mesh=t;end
while t<duration
    if ~detail.valid,status='PARAMETER_OUT_OF_RANGE';reason=detail.reason;break;end
    h=min([h,maxStep,grid(g)-t]);[zf,zHalf,ok,why]=trial(rhs,z,h,closed,coast);
    if ~ok
        if h<1e-7,status='PARAMETER_OUT_OF_RANGE';reason=why.reason;detail=why;break;end
        h=h/2;continue
    end
    ratio=max(abs(zHalf-zf)./(15*(tol(:)+relTol*abs(zHalf))));
    if ratio>1
        if h<1e-9,error('P8:Solver','Step refinement exhausted');end
        h=h*max(.2,.9*ratio^(-.2));continue
    end
    next=zHalf+(zHalf-zf)/15;oldT=t;
    if coast
        crossing=[~closed && z(2)>0 && next(2)<=0, z(1)>target && next(1)<=target];
        if any(crossing)
            eventDt=[Inf Inf];
            for k=find(crossing)
                index=[2 1];level=[0 target];lo=0;hi=h;
                while hi-lo>1e-9
                    dt=(hi+lo)/2;
                    [rough,mid,valid,why]=trial(rhs,z,dt,closed,coast);
                    mid=mid+(mid-rough)/15;
                    if ~valid,error('P8:Solver','Invalid interior event bracket: %s',why.reason);end
                    if mid(index(k))<=level(k),hi=dt;else,lo=dt;end
                end
                eventDt(k)=hi;
            end
            [h,k]=min(eventDt);[rough,next,valid,why]=trial(rhs,z,h,closed,coast);
            next=next+(next-rough)/15;
            if ~valid,error('P8:Solver','Invalid event state: %s',why.reason);end
            if k==1,next(2)=0;valve=t+h;closed=true;
            else,next(1)=target;t5=t+h;reason='NATURAL_5_PERCENT';end
        end
    end
    t=oldT+h;z=next;[~,detail]=rhs(z,closed);
    if ~detail.valid,status='PARAMETER_OUT_OF_RANGE';reason=detail.reason;break;end
    lastZ=z;lastClosed=closed;mesh(end+1,1)=t; %#ok<AGROW>
    reached=abs(t-grid(g))<10*eps(max(1,t));
    if reached,t=grid(g);g=g+1;end
    if reached || t==valve || isfinite(t5),savePoint();end
    if isfinite(t5),break;end
    h=min(maxStep,h*min(2,.9*max(ratio,1e-10)^(-.2)));
end
if strcmp(status,'PARAMETER_OUT_OF_RANGE') && ~isempty(mesh) && times(end)<mesh(end)
    % Recover the final qualified mesh point (including a partial save interval).
    [~,good]=rhs(lastZ,lastClosed);times(end+1,1)=mesh(end);states(end+1,:)=lastZ';saved{end+1,1}=good;
end
if coast && strcmp(status,'SUCCESS') && isnan(t5),reason='TIME_CENSORED';end
tr=struct('time_s',times,'states',states,'details',{saved},'mesh_s',mesh,'terminal',detail, ...
    'status',status,'reason',reason,'t5_s',t5,'valve_s',valve);
    function savePoint()
        times(end+1,1)=t;states(end+1,:)=z';saved{end+1,1}=detail;
    end
end

function [full,half,okay,why]=trial(rhs,start,dt,latch,coast)
    [full,okay,why]=rk(rhs,start,dt,latch,coast);half=full;
    if ~okay,return;end
    [mid,okay,why]=rk(rhs,start,dt/2,latch,coast);
    if okay,[half,okay,why]=rk(rhs,mid,dt/2,latch,coast);end
end

function [state,okay,why]=rk(rhs,start,dt,latch,coast)
    state=start;k=zeros(numel(start),4);arg=start;
    for j=1:4
        if coast && arg(2)<0,arg(2)=0;end
        try
            [k(:,j),why]=rhs(arg,latch);
        catch e
            if ~strcmp(e.identifier,'P8:Range'),rethrow(e);end
            why=struct('valid',false,'reason',e.message);
        end
        okay=why.valid;if ~okay,return;end
        if j<3,arg=start+dt*k(:,j)/2;else,arg=start+dt*k(:,j);end
    end
    state=start+dt*(k(:,1)+2*k(:,2)+2*k(:,3)+k(:,4))/6;
end
