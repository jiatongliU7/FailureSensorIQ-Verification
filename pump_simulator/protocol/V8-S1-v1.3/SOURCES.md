# 仪表来源与扩大检索

只采用厂家或计量指南。长周期漂移不按小时折减；参考型号不等于已有设备。

| ID | 型号/资料 | 位置 | 读取结果 | 链接 |
| --- | --- | --- | --- | --- |
| GUM | JCGM 100:2008 §5.2, correlated input quantities | §5.2, equations 13–16 | 差值须考虑协方差；同仪表不意味着全部系统误差抵消。 | [来源](https://www.iso.org/sites/JCGM/GUM/JCGM100/C045315e-html/C045315e_FILES/MAIN_C045315e/05_e.html) |
| PX309 | OMEGA PX309 | Specifications | ±0.25%综合非线性/滞后/重复性；未拆出完整短期配对预算。 | [来源](https://assets.omega.com/pdf/test-and-measurement-equipment/pressure/pressure-transducers/PX309.pdf) |
| S20 | WIKA S-20, PE81.61, 02/2026 | PDF p.2 | 同类参考：不重复性≤0.1% span；长期漂移不能按时长线性缩小。未据此给PX309分解误差。 | [来源](https://www.wika.com/media/Data-sheets/Pressure/Pressure-sensors/ds_pe8161_en_co.pdf) |
| PX409 | OMEGA PX409 USB / RS485 | Specifications | 同类数字压力仪表；综合精度和年漂移不等于独立短期重复性。 | [来源](https://assets.omega.com/manuals/M4707.pdf) |
| RTD | WIKA Pt100 Class A | Electrical temperature measurement FAQ | 保留原Class A元件允差与原读出链预算；按实际测点温度计算。 | [来源](https://www.wika.com/en-gb/faq.WIKA) |
| F5627 | Fluke 5627A industrial PRT | Specifications | 同类参考：所列漂移试验为420°C暴露100h后在0°C评价，不直接代表本泵运行温度下的短期配对稳定性。 | [来源](https://www.fluke.com/en-gb/product/accessories/temperature/5627a) |
| F1524 | Fluke 1523/1524 reference thermometer | PDF p.3 | PRT显示分辨率0.001°C；读出精度不能单独替代探头加读出链的重复性。 | [来源](https://media.fluke.com/2245f610-d293-4f13-bbc0-b10600678d43_original%20file.pdf) |
| RPM | Testo 465 | Technical data | 精度±0.02%读数±1 digit；1000rpm以上1rpm分辨率。 | [来源](https://www.testo.com/en-NZ/p/0563-0465) |
| HT5500 | Ono Sokki HT-5500 | Specifications | 扩大检索的同类转速计；模拟输出温漂不等于数字转速示值的短期重复性。 | [来源](https://www.onosokki.co.jp/English/hp_e/products/keisoku/revo/ht5500.html) |
| T40B | HBK T40B, B03406 rev.20 | PDF pp.2–3 | 100Nm档有重复性相对标准差≤0.03%及48h漂移≤0.03%量程；完整轴功率还需同步转速和采集链。 | [来源](https://www.hbm.com/fileadmin/mediapool/hbmdoc/technical/B03406.pdf) |
| PROBE | Micro-Epsilon eddyNCDT 3005 U1-M-C1 | PDF p.3 / printed p.11 | 1mm钢靶档：噪声0.5µm RMS、重复性<0.5µm、线性误差±2.5µm；探头/控制器各0.25µm/K；数字16bit、1kSa/s。 | [来源](https://www.micro-epsilon.com/fileadmin/download/excerpts/dax--eddyNCDT-3005--en.pdf) |
| MASS | OHAUS Explorer EX2202 instruction manual | PDF p.129, Table 9-3 | 2200g档：重复性标准差0.01g、分辨率0.01g、线性±0.02g、温漂3ppm/K。 | [来源](https://ohaus.ca/product/pdf/EX_HC_manual.pdf) |
| FERRO | Spectro Scientific FerroCheck 2000 series | Specifications | 铁磁性质量浓度：LOD 3ppm，重复性3%RSD；未给出可分离的整条短期稳定性/分辨率预算。 | [来源](https://www.spectrosci.com/product/ferrocheck-2000-series---ferrous-wear-metal-measurement-in-lubricants) |
| FWM | Parker Kittiwake FWM+ | PDF p.4, §3 | 同类铁磁质量浓度仪：分辨率分档，重复性限只在列举浓度点给出，并定义约95%双读数差值限。未将点值外推到低浓度全域。 | [来源](https://www.parker.com/content/dam/Parker-com/Literature/Hydraulic-Filter-Division-Europe/Websphere-Literature/Ferrous_Wear_Meter-Manual-MA-K30358-KW.pdf) |
| GILL | Gill WearDetect manual issue7 | Product overview | 捕获探头量不是混合油池质量浓度，不能直接拿其指标替换mg/L阈值。 | [来源](https://gillsc.com/wp-content/uploads/2024/05/WearDetect-Manual-Issue-7.pdf) |
| ACC | PCB 352C33 | Performance specifications | 底噪0.0015m/s² RMS、频响±5%、灵敏度±10%、横向≤5%；这些不是整条安装测量链的重复性。 | [来源](https://www.pcb.com/products?m=352C33) |
| NI9234 | NI-9234 specifications | Input noise / accuracy | 51.2kSa/s时典型输入噪声50µVrms；ADC位数不代表实际噪声，更不能把传感器噪声当作完整链噪声。 | [来源](https://www.ni.com/docs/en-US/bundle/ni-9234-specs/page/specs.html) |
| ENC | OMRON E6B2-C | Ratings / characteristics | 1024P/R选型；边沿上升时间与相位允差不能冒充测速周期重复性。 | [来源](https://www.ia.omron.com/products/family/487/specification.html) |
| CLOCK | NI cDAQ manual, original frozen source | 原冻结CLOCK来源 | 保留既有50ppm时钟及事件定位预算；本次网络读取超时，未据此加入新性能数字。 | [来源](https://download.ni.com/support/manuals/371801b.pdf) |
