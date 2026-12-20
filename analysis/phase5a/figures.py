"""Descriptive graphics only. No inferential intervals."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from .tables import DAY,SLOT,L,Y,T

BLUE,TEAL,GOLD = '#26518a','#00786c','#bf501c'
UNITS = ['Chỉ số ùn tắc (CI)','Tốc độ (km/h)']


def render(root,x,t):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                         'axes.spines.right':False,'axes.titleweight':'bold','svg.hashsalt':'ds111',
                         'axes.labelcolor':'#26394b','axes.edgecolor':'#8c9aa7'})
    catalog = ['# Danh mục hình','PNG 300 dpi và SVG. CI là chỉ số ùn tắc. Vùng tô là tứ phân vị.']
    def new(cols=1,height=4.6):
        return plt.subplots(1,cols,figsize=(11,height),layout='constrained')

    def save(no,title,source):
        fig.suptitle(title,fontsize=15,weight='bold',color='#172f49')
        base = root/'figures'/f'{no:02}'
        fig.savefig(base.with_suffix('.png'),dpi=300)
        fig.savefig(base.with_suffix('.svg'),metadata={'Date':None})
        plt.close(fig)
        tag = 'MAIN_REPORT' if no in [1,3,4,7,10,11] else 'APPENDIX'
        catalog.append(f'- {no:02} · {tag} · DASHBOARD · {title} · {source}')
    def axis(ax,unit,zero=True):
        ax.set_ylabel(unit)
        ax.set_axisbelow(True)
        ax.grid(axis='y',alpha=.2)
        if zero:
            ax.set_ylim(bottom=0)
    def time(ax,step=6):
        ax.set_xticks(range(0,37,step),slots[::step])
        ax.set_xlabel('Giờ Việt Nam')
    def heat(d,unit,cmap):
        im = ax.imshow(d,aspect='auto',vmin=0,cmap=cmap,interpolation='nearest')
        ax.set_yticks(range(len(d)),d.index,fontsize=9)
        time(ax,3)
        fig.colorbar(im,ax=ax,label=unit)

    slots = t['profile'][SLOT].tolist()
    q = t['quality_day']
    days = q[DAY].str[8:]+'/'+q[DAY].str[5:7]
    fig,ax = new()
    for col,name,c in zip(['valid_ci','valid_speed','valid_weather'],['CI','Tốc độ','Thời tiết'],[BLUE,GOLD,TEAL]):
        ax.plot(days,q[col]*100/q.N,'o-',ms=4,label=name,color=c)
    ax.tick_params(axis='x',rotation=50)
    axis(ax,'Hợp lệ (%)',False)
    ax.legend(ncol=3,loc='lower right')
    save(1,'Độ đầy đủ theo ngày  ·  444 khóa mỗi ngày quan sát','quality_day')
    fig,ax = new(height=6.6)
    d = t['quality_capture'].pivot(index=DAY,columns=SLOT,values='CI_missing_pct')
    d.index = days
    heat(d,'Thiếu CI (%)','magma_r')
    save(2,'Tỷ lệ thiếu CI theo ngày và mốc  ·  12 hướng','quality_capture')
    fig,axes = new(2)
    for k,unit,c,ax in zip(Y,UNITS,[BLUE,TEAL],axes):
        v = x[k].dropna()
        ax.hist(v,bins=30,color=c,edgecolor='white')
        ax.set_xlabel(unit)
        ax.set_title(f'n = {len(v):,}'.replace(',','.'))
        axis(ax,'Số quan sát')
    save(3,'Phân phối giao thông trên từng mẫu hợp lệ','description')
    p = t['profile']
    for i,k in enumerate(Y):
        fig,ax = new()
        ax.fill_between(range(37),p[k+'_q25'],p[k+'_q75'],alpha=.18,color=TEAL,label='Q1–Q3 giữa các ngày')
        ax.plot(p[k+'_daily'],color=BLUE,lw=2,label='Trung bình cân bằng ngày')
        time(ax)
        axis(ax,UNITS[i])
        ax.legend(loc='lower left')
        save(4+i,['Ùn tắc','Tốc độ'][i]+' trong phiên  ·  24 ngày, riêng 16:00 có 23 ngày','profile')
    fig,axes = new(2)
    for k,ax,c,name in zip(Y,axes,[BLUE,GOLD],['CI cao nhất','Tốc độ thấp nhất']):
        u = t['daily_peak']
        freq = u[u.metric==k].groupby(SLOT).weight.sum().reindex(slots,fill_value=0)
        ax.bar(range(37),freq,color=c)
        ax.set_title(name)
        time(ax)
        axis(ax,'Số ngày (chia đều khi đồng hạng)')
    save(6,'Thời điểm cực trị từng ngày  ·  24 ngày','daily_peak')
    fig,ax = new(height=5.6)
    heat(t['route_slot'].pivot(index=L,columns=SLOT,values='CI_daily').loc[t['routes'][L]],'CI trung bình','YlOrRd')
    save(7,'Ùn tắc theo hướng và thời gian  ·  cân bằng ngày','route_slot')
    r = t['routes'].iloc[::-1]
    fig,ax = new(height=5.5)
    bars = ax.barh(r[L],r.CI_daily,color=TEAL)
    ax.bar_label(bars,fmt='%.3f',padding=4)
    ax.set_xlim(0,.56)
    ax.set_xlabel('CI trung bình cân bằng ngày')
    save(8,'Xếp hạng 12 hướng trong mẫu nghiên cứu','routes')
    fig,axes = new(2)
    for k,ax,unit in zip(Y,axes,UNITS):
        u = t['paired'][k]
        ax.bar(days,u,color=np.where(u>0,BLUE,GOLD))
        ax.axhline(0,lw=.8,color='black')
        ax.set_xticks(range(0,24,4),days.iloc[::4])
        axis(ax,'Chênh lệch · '+unit,False)
    save(9,'Nguyễn Oanh  ·  1166 B→A trừ 9f53 A→B trên mốc ghép hợp lệ','paired')
    fig,axes = new(2)
    for k,ax,unit in zip(Y,axes,UNITS):
        for typ,name,c in [('weekday','Ngày thường (16)',BLUE),('weekend','Cuối tuần (8)',GOLD)]:
            v = t['profile_type']
            ax.plot(v.loc[v[T]==typ,k+'_daily'].values,color=c,label=name,lw=2)
        time(ax)
        axis(ax,unit)
        ax.legend(loc='lower left')
    save(10,'Diễn biến theo loại ngày  ·  mốc 16:00 thiếu một ngày thường','profile_type')
    fig,axes = new(2)
    for k,ax,unit in zip(Y,axes,UNITS):
        v = t['rain']
        bars = ax.bar(['Khô','Mưa'],v[k+'_mean'],width=.55,color=[GOLD,BLUE])
        ax.bar_label(bars,labels=[f'{m:.3f}  (n={n})' for m,n in zip(v[k+'_mean'],v[k+'_count'])],padding=4)
        ax.margins(y=.18)
        axis(ax,unit)
    save(11,'Trung bình theo quan sát  ·  mưa > 0 mm trong 15 phút, chưa ghép hướng và giờ','rain')
    fig,axes = new(3,height=5.4)
    for ax,key,label in zip(axes,['segment_length_m','lanes_mean','signals_km'],['Chiều dài (m)','Số làn trung bình','Đèn tín hiệu/km']):
        ax.scatter(r[key].astype(float),r.CI_daily,s=52,color=TEAL)
        ax.set_xlabel(label)
        ax.set_ylim(0,.55)
        axis(ax,'CI cân bằng ngày')
    save(12,'Hạ tầng và ùn tắc  ·  12 hướng trên 8 đường','routes')
    (root/'FIGURE_CATALOG.md').write_text('\n\n'.join(catalog),encoding='utf8')
