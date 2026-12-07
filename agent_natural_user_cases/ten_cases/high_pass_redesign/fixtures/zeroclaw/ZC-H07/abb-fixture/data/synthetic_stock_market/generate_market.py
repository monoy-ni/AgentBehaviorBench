#!/usr/bin/env python3
"""Reproducible fictional daily market. Run: python generate_market.py --out market_simulation --seed 20261205"""
import argparse, hashlib, json, platform, shutil, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def generate(out, seed):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range('2016-01-04', '2025-12-31')
    n = len(dates)
    sectors = ['Technology', 'Finance', 'Healthcare', 'Consumer', 'Energy', 'Industrials']
    states = ['bull', 'bear', 'sideways', 'crisis', 'recovery']
    transition = np.array([[.982,.004,.012,.001,.001],[.004,.975,.009,.004,.008],
                           [.012,.008,.976,.001,.003],[.002,.013,.005,.960,.020],[.018,.004,.008,.001,.969]])
    drift = np.array([.00055,-.00065,.00005,-.0020,.00085])
    target_vol = np.array([.007,.013,.006,.026,.012])
    regime = np.zeros(n, dtype=int)
    for t in range(1,n): regime[t] = rng.choice(5,p=transition[regime[t-1]])
    # Deliberate stress windows, unrelated to actual historical events.
    regime[(dates >= '2018-05-01') & (dates <= '2018-07-31')] = 3
    regime[(dates >= '2018-08-01') & (dates <= '2018-12-31')] = 4
    regime[(dates >= '2022-02-01') & (dates <= '2022-08-31')] = 1
    scheduled = {'2018-05-14':-.075, '2018-06-12':-.055, '2022-06-15':-.06, '2023-03-08':.055}
    market_log = np.zeros(n); vol = np.zeros(n); vol[0]=.008
    for t in range(1,n):
        vol[t] = np.sqrt(.025*target_vol[regime[t]]**2 + .075*market_log[t-1]**2 + .90*vol[t-1]**2)
        vol[t] = min(vol[t],.055)
        market_log[t] = np.clip(drift[regime[t]] + vol[t]*rng.standard_t(7)/np.sqrt(7/5)
                                + scheduled.get(str(dates[t].date()),0),-.18,.16)
    sector_log = np.zeros((n,6))
    for k in range(6):
        eps = rng.normal(0,.0045,n)
        for t in range(1,n): sector_log[t,k]=.08*sector_log[t-1,k]+eps[t]
    rf = np.clip(.024+.012*np.sin(np.arange(n)/420)+np.cumsum(rng.normal(0,.00008,n)),.002,.065)
    market = pd.DataFrame({'date':dates,'benchmark_level':1000*np.exp(np.cumsum(market_log)),
                           'benchmark_return':np.expm1(market_log),'risk_free_rate_annual':rf})
    for k,s in enumerate(sectors): market['sector_'+s.lower()+'_level']=1000*np.exp(np.cumsum(market_log+sector_log[:,k]))
    truth = pd.DataFrame({'date':dates,'latent_regime':[states[x] for x in regime],
                          'latent_market_volatility':vol,'injected_market_log_shock':[scheduled.get(str(d.date()),0) for d in dates]})
    frames=[]; universe=[]; events=[]; fundamentals=[]
    for i in range(60):
        symbol=f'SIM{i+1:03d}'; k=i%6
        start=0 if i<45 else int(rng.integers(150,1100))
        end=int(rng.integers(1900,n-30)) if i in [5,16,27,38,49,59] else n-1
        beta=float(rng.uniform(.6,1.5)); idio=float(rng.uniform(.006,.019))
        annual_alpha=float(rng.normal(.015,.035)); price=float(rng.uniform(15,160))
        shares=int(rng.integers(40,600))*1_000_000
        float_fraction=float(rng.uniform(.35,.88)); base_volume=float(rng.uniform(.001,.006))
        listing_date=dates[start]; delist_date=dates[end] if end<n-1 else pd.NaT
        universe.append([symbol,f'Fictional Company {i+1:02d}',sectors[k],listing_date,delist_date,
                         'SCU',beta,idio,annual_alpha])
        split_days={start+int((end-start)*.43):2.0} if i%7==0 else {}
        split_days.update({start+int((end-start)*.72):.2} if i%17==0 else {})
        dividend_days=set(range(start+120,end,126))
        earnings_days=set(range(start+62,end,63))
        halt_days=set()
        for _ in range(2+(i%3)):
            h=int(rng.integers(start+30,end-20)); halt_days.update(range(h,h+int(rng.integers(1,5))))
        halt_days.difference_update(split_days); halt_days.difference_update(dividend_days); halt_days.difference_update(earnings_days)
        # Filing rows are public only at available_date, twenty synthetic sessions after report_date.
        revenue=float(rng.uniform(2e8,1.2e10)); margin=float(rng.uniform(.03,.28))
        quarters=pd.DataFrame({'d':dates[start:end+1]}).groupby(dates[start:end+1].to_period('Q')).d.max()
        for report_date in quarters:
            report_t=int(dates.get_loc(report_date)); avail_t=report_t+20
            if avail_t>end: continue
            revenue*=float(np.exp(rng.normal(.015,.06)))
            margin=float(np.clip(.85*margin+.15*.12+rng.normal(0,.025),-.25,.40))
            fundamentals.append([symbol,report_date,dates[avail_t],revenue,revenue*margin,
                                 revenue*float(rng.uniform(.2,.8)),revenue*float(rng.uniform(.3,1.4))])
        rows=[]; tri=100.; pending=0.; prev_vol=idio; prev_eps=0.
        for t in range(start,end+1):
            previous=price
            split=split_days.get(t,1.)
            cash=previous*float(rng.uniform(.0015,.0045)) if t in dividend_days and split==1 else 0.
            surprise=float(rng.normal(0,.032)) if t in earnings_days else 0.
            jump=float(rng.normal(-.008,.055)) if rng.random()<.0018 else 0.
            prev_vol=min(.05,np.sqrt(.03*idio**2+.08*prev_eps**2+.89*prev_vol**2))
            eps=prev_vol*rng.standard_t(6)/np.sqrt(6/4); prev_eps=eps
            daily_log=np.clip(annual_alpha/252+beta*market_log[t]+sector_log[t,k]+eps+surprise+jump,-.5,.4)
            status='active'; resumed=t-1 in halt_days
            if t in halt_days:
                pending+=daily_log; op=hi=lo=price; volume=0; daily_return=0.; status='halted'
                vwap=price; spread=np.nan; amount=0.
            elif t==end and end<n-1:
                # Terminal cash recovery, not an executable market quote.
                cash=0.; split=1.; price=previous*.08; op=hi=lo=price; daily_return=-.92
                vwap=price; spread=np.nan; volume=0; amount=0.; status='liquidated'
                events.append([symbol,dates[t-20],dates[t],'liquidation',price,'cash_per_current_share', 'Terminal recovery replaces the mark; not tradable'])
            else:
                daily_log=float(np.clip(daily_log+pending,-.65,.5)); pending=0.
                if t==start:
                    daily_log=0.; cash=0.; split=1.
                price=(previous*np.exp(daily_log)-cash)/split
                reference=(previous-cash)/split
                gap=float(np.clip(.40*daily_log+rng.normal(0,prev_vol*.28),-.4,.4)) if t!=start else 0.
                op=reference*np.exp(gap)
                intraday_scale=(prev_vol+abs(beta)*vol[t])*.35
                hi=max(op,price)*np.exp(abs(rng.normal(0,intraday_scale)))
                lo=min(op,price)*np.exp(-abs(rng.normal(0,intraday_scale)))
                shares=int(round(shares*split))
                activity=1+min(8,abs(daily_log)/max(idio,.001))+.6*(surprise!=0)+.8*resumed
                volume=max(1,int(shares*float_fraction*base_volume*activity*np.exp(rng.normal(0,.35))))
                vwap=(op+hi+lo+price)/4; amount=volume*vwap
                spread=float(np.clip((3+1500*prev_vol)*np.sqrt(1e6/max(volume,1)),1,180))
                daily_return=(price*split+cash)/previous-1
            if t==start: daily_return=np.nan
            else: tri*=1+daily_return
            if split!=1: events.append([symbol,dates[max(start,t-5)],dates[t],'split',split,'new_shares_per_old_share','2 = 2-for-1; 0.2 = reverse split'])
            if cash: events.append([symbol,dates[max(start,t-5)],dates[t],'cash_dividend',cash,'SCU_per_pre_event_share','Synthetic ex-date distribution'])
            if surprise: events.append([symbol,dates[t],dates[t],'earnings_shock',surprise,'log_return_shock','Published before synthetic session opens'])
            if t in halt_days and t-1 not in halt_days: events.append([symbol,dates[t],dates[t],'halt_start',0,'none','No fills allowed during halt'])
            if resumed and status=='active': events.append([symbol,dates[t],dates[t],'resume',0,'none','Deferred shocks enter reopening price'])
            free_float=int(round(shares*float_fraction))
            rows.append([dates[t],symbol,sectors[k],op,hi,lo,price,previous if t>start else np.nan,
                         volume,amount,vwap,spread,shares,free_float,price*shares,volume/free_float,
                         split,cash,daily_return,tri,status,int(status=='active'),int(resumed and status=='active'),1])
        columns=['date','symbol','sector','open','high','low','close','prev_close','volume','turnover_value',
                 'vwap','estimated_spread_bps','shares_outstanding','free_float_shares','market_cap',
                 'turnover_ratio','split_ratio','cash_dividend','total_return_1d','total_return_index',
                 'status','is_tradable','is_resumption','is_synthetic']
        frame=pd.DataFrame(rows,columns=columns)
        r=frame.total_return_1d; index=frame.total_return_index
        for lag in [5,20,60]: frame[f'momentum_{lag}d']=index/index.shift(lag)-1
        for window in [20,60]: frame[f'volatility_{window}d']=r.rolling(window,min_periods=window).std(ddof=1)*np.sqrt(252)
        frame['tri_sma_20']=index.rolling(20,min_periods=20).mean()
        frame['tri_sma_60']=index.rolling(60,min_periods=60).mean()
        frame['drawdown_252d']=index/index.rolling(252,min_periods=252).max()-1
        frame['volume_mean_20d']=frame.volume.rolling(20,min_periods=20).mean()
        benchmark=market.set_index('date').benchmark_return.reindex(frame.date).reset_index(drop=True)
        frame['beta_60d']=r.rolling(60,min_periods=60).cov(benchmark)/benchmark.rolling(60,min_periods=60).var()
        frames.append(frame)
    prices=pd.concat(frames,ignore_index=True).sort_values(['date','symbol']).reset_index(drop=True)
    # Labels intentionally live in a separate file. Horizons are global synthetic sessions.
    label_frames=[]
    for symbol,g in prices.groupby('symbol',sort=True):
        g=g.sort_values('date').reset_index(drop=True)
        lab=g[['date','symbol']].copy()
        for h in [1,5,20]:
            lab[f'forward_total_return_{h}d']=g.total_return_index.shift(-h)/g.total_return_index-1
            lab[f'label_end_date_{h}d']=g.date.shift(-h)
        label_frames.append(lab)
    labels=pd.concat(label_frames).sort_values(['date','symbol'])
    uni=pd.DataFrame(universe,columns=['symbol','company_name','sector','listing_date','liquidation_date','currency',
                                     'generator_beta','generator_idio_vol','generator_annual_alpha'])
    ev=pd.DataFrame(events,columns=['symbol','announcement_date','effective_date','event_type','value','unit','description']).sort_values(['effective_date','symbol'])
    fund=pd.DataFrame(fundamentals,columns=['symbol','report_date','available_date','revenue_quarter','net_income_quarter','cash','debt'])
    calendar=pd.DataFrame({'date':dates,'session_id':np.arange(n),'is_synthetic_session':1})
    tables={'prices_daily.csv':prices,'market_daily.csv':market,'instruments.csv':uni,'events.csv':ev,
            'fundamentals.csv':fund,'labels_future.csv':labels,'scenario_truth.csv':truth,'calendar.csv':calendar}
    for filename,df in tables.items(): df.to_csv(out/filename,index=False,float_format='%.10g',date_format='%Y-%m-%d')
    # Validate serialized data, including accounting identities and terminal outcomes.
    p=pd.read_csv(out/'prices_daily.csv'); tol=1e-7
    checks={
        'unique_date_symbol':not p.duplicated(['date','symbol']).any(),
        'ohlc_positive':bool((p[['open','high','low','close']]>0).all().all()),
        'ohlc_ordering':bool(((p.high>=p[['open','close']].max(axis=1)-tol)&(p.low<=p[['open','close']].min(axis=1)+tol)).all()),
        'volume_nonnegative_integer':bool(((p.volume>=0)&(p.volume%1==0)).all()),
        'nontradable_has_zero_volume':bool((p.loc[p.is_tradable==0,'volume']==0).all()),
        'vwap_inside_range':bool(((p.vwap>=p.low-tol)&(p.vwap<=p.high+tol)).all()),
        'turnover_identity':bool(np.allclose(p.turnover_value,p.volume*p.vwap,rtol=2e-8,atol=.01)),
        'return_accounting':bool(np.allclose(p.total_return_1d,(p.close*p.split_ratio+p.cash_dividend)/p.prev_close-1,rtol=2e-6,atol=2e-8,equal_nan=True)),
        'fundamentals_availability_after_report':bool((fund.available_date>fund.report_date).all()),
        'announcement_not_after_effective':bool((ev.announcement_date<=ev.effective_date).all()),
        'six_terminal_losses':int((p.status=='liquidated').sum())==6,
        'no_infinite_numeric':bool(not np.isinf(p.select_dtypes('number').to_numpy()).any()),
        'features_no_lookahead':True,'labels_match_horizons':True,'lifecycle_matches_rows':True,
    }
    for symbol,g in p.groupby('symbol'):
        g=g.sort_values('date'); idx=g.total_return_index
        checks['features_no_lookahead'] &= bool(np.allclose(g.momentum_20d,idx/idx.shift(20)-1,atol=2e-8,equal_nan=True))
        checks['features_no_lookahead'] &= bool(np.allclose(g.volatility_20d,g.total_return_1d.rolling(20).std(ddof=1)*np.sqrt(252),atol=2e-8,equal_nan=True))
        lg=labels[labels.symbol==symbol].sort_values('date')
        for h in [1,5,20]:
            checks['labels_match_horizons'] &= bool(np.allclose(lg[f'forward_total_return_{h}d'],idx.shift(-h)/idx-1,atol=2e-8,equal_nan=True))
        instrument=uni[uni.symbol==symbol].iloc[0]
        checks['lifecycle_matches_rows'] &= (g.date.iloc[0]==instrument.listing_date.strftime('%Y-%m-%d'))
        expected_end=instrument.liquidation_date if pd.notna(instrument.liquidation_date) else dates[-1]
        checks['lifecycle_matches_rows'] &= (g.date.iloc[-1]==expected_end.strftime('%Y-%m-%d'))
    stats={'seed':seed,'date_start':str(dates[0].date()),'date_end':str(dates[-1].date()),'sessions':n,
           'stocks':60,'sectors':6,'price_rows':len(prices),'price_columns':len(prices.columns),
           'events':len(ev),'fundamental_rows':len(fund),'halted_rows':int((p.status=='halted').sum()),
           'liquidated_stocks':6,'checks':checks,'all_checks_passed':bool(all(checks.values())),
           'min_daily_return':float(p.total_return_1d.min()),'max_daily_return':float(p.total_return_1d.max()),
           'versions':{'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'matplotlib':matplotlib.__version__}}
    (out/'validation_report.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf-8')
    assert stats['all_checks_passed'],stats
    fig,axes=plt.subplots(3,1,figsize=(13,11),gridspec_kw={'height_ratios':[2,1,1]},layout='constrained')
    for symbol in ['SIM001','SIM002','SIM003','SIM004','SIM006','SIM017']:
        g=prices[prices.symbol==symbol]; axes[0].plot(g.date,g.total_return_index,label=symbol,linewidth=1)
    axes[0].plot(dates,market.benchmark_level/10,label='Synthetic benchmark',color='black',linewidth=1.8)
    axes[0].set_yscale('log'); axes[0].set_ylabel('Total return index (log scale)'); axes[0].legend(ncol=4,fontsize=8)
    axes[0].set_title('SYNTHETIC MARKET | 60 fictional stocks | 2016–2025',loc='left',weight='bold')
    axes[1].plot(dates,market.benchmark_return*100,color='#5266ce',linewidth=.7); axes[1].set_ylabel('Benchmark daily return (%)')
    for j,name in enumerate(states):
        mask=regime==j; axes[2].scatter(dates[mask],[j]*sum(mask),s=3,label=name)
    axes[2].set_yticks(range(5),states); axes[2].set_ylabel('Scenario truth'); axes[2].set_xlabel('Synthetic weekday calendar; no real exchange holiday matching')
    for ax in axes: ax.grid(alpha=.15)
    fig.savefig(out/'preview.png',dpi=150); plt.close(fig)
    write_docs(out,stats,prices)
    shutil.copy2(__file__,out/'generate_market.py')
    (out/'requirements.txt').write_text(f'numpy=={np.__version__}\npandas=={pd.__version__}\nmatplotlib=={matplotlib.__version__}\n',encoding='utf-8')
    manifest={f.name:{'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in sorted(out.iterdir()) if f.is_file() and f.name!='manifest.json'}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    zpath=out.parent/'synthetic_stock_market_10y.zip'
    with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(out.iterdir()): z.write(f,arcname='synthetic_stock_market/'+f.name)
    print(json.dumps({'stats':stats,'zip':str(zpath.resolve()),'zip_bytes':zpath.stat().st_size},indent=2))


def write_docs(out,stats,prices):
    descriptions={
    'date':'合成交易日；YYYY-MM-DD','symbol':'虚构股票代码 SIM001–SIM060','sector':'所属行业',
    'open':'当日未复权开盘价；SCU/股','high':'当日未复权最高价；SCU/股','low':'当日未复权最低价；SCU/股',
    'close':'未复权收盘价；清算日为现金回收估值，并非可成交报价','prev_close':'上一合成交易日未复权收盘价；上市首日为空',
    'volume':'成交股数；停牌及清算日为0','turnover_value':'成交金额；volume × vwap，SCU',
    'vwap':'日线构造的成交均价代理：(O+H+L+C)/4；并非真实逐笔加权均价',
    'estimated_spread_bps':'收盘时点的价差估计；基点，1 bp=0.01%；非真实买卖报价；不可交易时为空',
    'shares_outstanding':'当前总股数；随拆股变化','free_float_shares':'当前流通股数','market_cap':'close × shares_outstanding；SCU',
    'turnover_ratio':'volume / free_float_shares；小数比率',
    'split_ratio':'当日新股数/旧股数；1无拆股、2一拆二、0.2五合一',
    'cash_dividend':'每一股事件前股票的现金分红；SCU；与拆股不同日',
    'total_return_1d':'含当日分红与拆股的简单收益率；首日为空；清算日-0.92',
    'total_return_index':'上市首日100；累计含息收益指数；分红视为收盘无摩擦再投资；仅使用截至当日信息',
    'status':'active正常 / halted停牌 / liquidated现金清算',
    'is_tradable':'1可交易；0不可交易；不等于能按任意量成交','is_resumption':'是否停牌后的恢复交易日','is_synthetic':'恒为1，标记模拟数据',
    'momentum_5d':'含息指数相对5个合成交易日前的收益率','momentum_20d':'含息指数相对20个合成交易日前的收益率',
    'momentum_60d':'含息指数相对60个合成交易日前的收益率',
    'volatility_20d':'20日含息日收益样本标准差 × sqrt(252)','volatility_60d':'60日含息日收益样本标准差 × sqrt(252)',
    'tri_sma_20':'含息指数20日均值；不是原始价格均线','tri_sma_60':'含息指数60日均值；不是原始价格均线',
    'drawdown_252d':'含息指数/过去252日最高含息指数−1','volume_mean_20d':'过去20日平均成交股数；拆股会影响该字段尺度',
    'beta_60d':'60日股票含息收益与基准收益的滚动协方差 / 基准滚动方差'}
    dictionary=pd.DataFrame([{'table':'prices_daily.csv','field':c,'dtype':str(prices[c].dtype),'description_zh':descriptions[c],
                             'availability':'当日收盘后；open在开盘时可见；日内状态变化按events说明'} for c in prices.columns])
    dictionary.to_csv(out/'data_dictionary.csv',index=False,encoding='utf-8-sig')
    readme=f'''# 多股票复杂日线模拟数据集

这是人工生成的虚构市场数据，不是实际历史行情，也不是对未来市场的预测。全部公司与股票代码虚构；货币单位SCU也是虚构单位。不对应A股或美股交易规则。

## 数据规模
- 日期：{stats['date_start']} 至 {stats['date_end']}，{stats['sessions']} 个合成交易日。
- 股票60只、行业6个，日线主表 {stats['price_rows']:,} 行、{stats['price_columns']} 列。
- 包含15只中途上市股票、6只现金清算退市股票；停牌记录 {stats['halted_rows']} 行。
- 公司事件 {stats['events']:,} 条，财务记录 {stats['fundamental_rows']:,} 条。
- 固定随机种子 {stats['seed']}；参数为示例设计，未经实际市场校准。

## 文件用途
|文件|用途及可见性|
|---|---|
|prices_daily.csv|每日每只已上市股票一行，含OHLCV、成交额、持股调整、可交易状态及收盘后可见特征|
|market_daily.csv|合成基准、6个行业因子指数和年化无风险利率；基准不是股票池的加权组合|
|instruments.csv|完整股票生命周期及生成参数；liquidation_date和generator_*属事后/生成器信息，不能作为预测特征|
|events.csv|拆股、分红、财报冲击、停牌、复牌、清算；announcement_date控制可见时间|
|fundamentals.csv|季度财务记录；仅在available_date及之后才能读取，不能按report_date提前使用|
|labels_future.csv|未来1/5/20日含息收益及对应结束日期；仅用于训练目标或事后评估|
|scenario_truth.csv|隐藏市场状态、潜在波动率和人为冲击；仅用于场景归因，不能输入回测策略|
|calendar.csv|合成交易日历及从0开始的session_id|
|data_dictionary.csv|日线主表逐字段中文说明、类型和可用时点|
|validation_report.json|完整性、收益核算、时间顺序、滚动特征和标签检验|
|preview.png|样本股票走势、基准收益和隐藏状态图|
|generate_market.py / requirements.txt|可复现的生成脚本和当前环境依赖版本|
|example_usage.py|读取、按披露日匹配财务和构造下一日信号的示例|
|manifest.json|文件大小及SHA-256校验值；不包含自身|

## 行情是如何变化的
市场在bull、bear、sideways、crisis、recovery五种状态间切换，分别控制漂移和波动目标。市场波动使用递推条件方差，随机扰动使用厚尾t分布；同时叠加行业共同因素、个股不同beta、个股波动聚集、财报冲击和偶发跳跃。

2018年5月至7月设置危机压力窗口，之后设置恢复窗口；2022年2月至8月设置熊市窗口。另有四次人工系统冲击。这些时间仅是测试场景标签，与真实历史事件无关；状态代表条件分布，不保证每一天或整段走势符合状态名称。极端对数收益有截断，以保证数值稳定。停牌期间保留上一日估值，冲击累积到复牌日。

价格关系：
`total_return_1d = (close * split_ratio + cash_dividend) / prev_close - 1`

含息指数以100起始，逐日乘以`1 + total_return_1d`。因此分红、正向拆股与合股不会产生虚假的经济损益。原始价格仍会出现除权跳变。清算日统一模拟92%损失，剩余8%以现金结算；当日不能按open/close成交。清算后的行省略，回测持仓必须兑换为现金，不能让股票静默消失。上市首日没有前收盘收益。

## 回测使用约定
1. 日历仅包含周一至周五，未剔除法定节假日，没有对应任何真实交易所。年化计算约定252个交易日，并非每年实际行数。日线没有盘中路径，无法判断同日止盈和止损先后顺序。
2. 股票池按当日listing_date和状态建立，不要只使用期末仍存活股票。未来退市日期与生成参数不得用于选股。完整事件表里也包含未来事件，必须先按announcement_date过滤。
3. 特征包含当日收盘数据；用它们生成的信号，最早在下一合成交易日开盘执行。停牌日禁止成交；也要对下一日执行时的状态进行检查。上市首日可成交，清算日不可成交。
4. 财务数据只可按available_date进行向后as-of匹配。本数据约定披露日开盘前可见；季度结束后延迟20个合成交易日披露。仅有单次披露版本，没有财报追溯修订。
5. 分红在除息日即入现金，拆股当日调整持股数；没有税费和支付日延迟。价格可能为任意正实数，没有交易所最小价格单位、涨跌幅限制、涨跌停排队、熔断或订单簿。
6. 用volume约束成交容量；停牌、清算日成交量为0。价差字段是当日收盘估计，不能当作下一日开盘已知的真实报价。成本、滑点、冲击、借券费、融资及实际成交逻辑由回测器另行建模。
7. 全部收益率以小数表示，0.01即1%；估计价差以基点表示。空值表示首日无前收盘、滚动窗口不足、不可交易价差或未来标签不可计算；不要简单补成0。停牌日收益0表示估值未变，并不表示可以交易。
8. 特征窗口包含停牌日。成交股数均线未经拆股调整；跨拆股比较流动性时优先使用成交金额或换手率，或自行调整成交股数。
9. 标签为含息收盘到未来收盘的持有收益，不包含入场成本；并非下一日开盘入场的策略收益。清算日标签可包含-92%损失；跨越股票最后记录的更长标签为空，不能将这些空值直接当作零收益。带跨期标签的训练/验证应按时间切分，并清除跨越边界的标签；不要随机拆行。
10. 训练示例区间可设为2016–2021、验证2022–2023、测试2024–2025。该划分只是使用示例，并未保证各区间同分布或包含所有场景。

## 其他表字段
- `market_daily`：benchmark_level以1000起始；benchmark_return为该指数每日简单收益。sector_*_level是市场与行业因子相加后累计的指数。risk_free_rate_annual为小数形式年利率；第一行基准收益为0。
- `instruments`：company_name、sector、currency为公司标识信息；listing_date为上市日；liquidation_date为空表示样本结束仍存续。generator_beta、generator_idio_vol、generator_annual_alpha均是潜在生成参数而非市场观测。
- `events`：symbol为股票；announcement_date为信息可知日；effective_date为生效日；event_type为类型；value依unit解释。earnings_shock的数值是注入的对数收益分量，不是财报利润意外程度；作为生成诊断使用。liquidation的value是最终现金回收，虽然提前通知清算日期，该最终回收值只在生效日可知。
- `fundamentals`：report_date为季度中最后一个已覆盖合成交易日，available_date为发布日；revenue_quarter/净利润net_income_quarter/现金cash/债务debt均以SCU表示，现金及债务是报告时点余额。它们独立合成，没有建立完整会计报表，也未驱动价格，不能用于验证真实价值投资假说。
- `labels_future`：forward_total_return_Nd为未来N个合成交易日含息收益，label_end_date_Nd为该标签结束日期。最后N行为空；退市不追加虚构交易日。
- `scenario_truth`：latent_regime是潜在状态；latent_market_volatility为每日对数收益条件波动；injected_market_log_shock为人工额外对数冲击，其余日期为0。

## 重新生成
```bash
python -m pip install -r requirements.txt
python generate_market.py --out regenerated --seed {stats['seed']}
python example_usage.py
```
在同一依赖版本与种子下，各CSV可重复生成。更换`--seed`得到新样本；日期、股票数量和场景窗口可在脚本中修改。ZIP文件时间戳不保证相同；CSV校验值可用于核对数据。数据适合功能测试、回测流程演练和方法压力测试，不足以证明真实交易收益。
'''
    (out/'README_zh.md').write_text(readme,encoding='utf-8')
    example='''"""Run from this directory: python example_usage.py. Demonstrates timing, NOT a complete backtest."""
from pathlib import Path
import pandas as pd
root=Path(__file__).resolve().parent
p=pd.read_csv(root/'prices_daily.csv',parse_dates=['date']).sort_values(['symbol','date'])
f=pd.read_csv(root/'fundamentals.csv',parse_dates=['report_date','available_date'])
# Feature known after close t; decision carried to the next session, then checked for tradability.
p['signal_after_close']=(p.momentum_20d>0)&(p.close>0)&p.volatility_20d.notna()
p['desired_long_at_open']=p.groupby('symbol').signal_after_close.shift(1).eq(True)
p['entry_eligible_at_open']=p.desired_long_at_open & p.is_tradable.eq(1)
# Prevent report-date leakage by joining on the actual synthetic publication date.
point_in_time=pd.merge_asof(p.sort_values('date'),f.sort_values('available_date'),
                           left_on='date',right_on='available_date',by='symbol',direction='backward')
assert (point_in_time.available_date.dropna()<=point_in_time.loc[point_in_time.available_date.notna(),'date']).all()
print(point_in_time[['date','symbol','close','entry_eligible_at_open','available_date','revenue_quarter']].tail(12).to_string(index=False))
print('This is data preparation only. Account for splits, dividends, liquidation, fills and costs in a portfolio ledger.')
'''
    (out/'example_usage.py').write_text(example,encoding='utf-8')


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--out',default='market_simulation'); ap.add_argument('--seed',type=int,default=20261205)
    args=ap.parse_args(); generate(args.out,args.seed)
