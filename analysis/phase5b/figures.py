"""Additional figures for the statistical report."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from .core import OUT,Y,D,R,days,T,weekend
from ..phase5a.figures import BLUE,TEAL,GOLD


def plot(t,ref):
    path = OUT/'figures'
    path.mkdir(exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                         'axes.spines.right':False,'axes.titleweight':'bold','svg.hashsalt':'ds111b',
                         'axes.labelcolor':'#26394b','axes.edgecolor':'#8c9aa7'})
    def new(n=2,h=4.6):
        return plt.subplots(1,n,figsize=(11,h),layout='constrained')
    def save(j,title,note):
        fig.suptitle(title,fontsize=14,color='#172f49',weight='bold')
        fig.supxlabel(note,fontsize=9,color='#26394b')
        for ext in ['svg','png']:
            fig.savefig(path/f'{j:02}.{ext}',dpi=300,metadata={'Date':None} if ext=='svg' else {})
        plt.close(fig)
    units = ['Chỉ số ùn tắc (CI)','Tốc độ (km/h)']
    for j,names,labels,title in [
            (1,['week','paired'],['Cuối tuần − ngày thường','Nguyễn Oanh · 1166 − 9f53'],'Chênh lệch trung bình ngày và khoảng bootstrap 95%'),
            (2,['rain_pool','rain_day','rain_cell','rain_weighted'],['Gộp quan sát','Trong ngày','Cân bằng ô','Ô theo số mẫu'],'Mưa trừ khô  ·  kết quả thay đổi theo cách gộp')]:
        fig,axes = new(h=3.9)
        for ax,k,unit in zip(axes,Y,units):
            z = t['effects'].query('metric==@k').set_index('estimate').loc[names]
            ax.axvline(0,c='#677585',ls='--')
            for i,r in enumerate(z.itertuples()):
                c = GOLD if r.contains_zero else BLUE
                ax.plot([r.low,r.high],[i,i],lw=3,color=c)
                ax.scatter(r.point,i,c=c,s=70,zorder=4)
                ax.annotate(f'{r.point:+.4f}',(r.point,i),xytext=(0,10),textcoords='offset points',ha='center')
            ax.set_yticks(range(len(z)),labels if k=='CI' else [])
            ax.set_ylim(len(z)-.45,-.65)
            ax.set_xlabel('Chênh lệch · '+unit)
            ax.margins(x=.12)
        save(j,title,'10.000 mẫu bootstrap phân tầng ngày · 24 ngày · '+('Cặp 1166 B→A và 9f53 A→B cùng mốc' if j==1 else '19 ngày có cả hai trạng thái · 444 ô ban đầu, số ô thay đổi khi lấy mẫu'))
    dates = [d[8:]+'/'+d[5:7] for d in days]
    for j in [3,4]:
        fig,axes = new()
        for ax,k,unit in zip(axes,Y,units):
            v = t['daily'][k] if j==3 else t['loo'].query("metric==@k and estimate=='week'").value.to_numpy()
            ax.grid(axis='y',alpha=.2)
            ax.set_axisbelow(True)
            for flag,c,name in [(False,BLUE,'Ngày thường'),(True,GOLD,'Cuối tuần')]:
                idx = np.flatnonzero(weekend==flag)
                ax.scatter(idx,v[idx],c=c,label=name,s=46)
            ax.set_xticks(range(0,24,3),dates[::3],rotation=30)
            ax.set_ylabel(unit if j==3 else 'Hiệu · '+unit)
            ax.legend(loc='lower center',bbox_to_anchor=(.5,1),ncol=2,fontsize=8)
            if j==4:
                ax.axhline(0,color='gray')
                ax.axhline(t['effects'].query("metric==@k and estimate=='week'").point.iloc[0],color=TEAL,ls='--')
        save(j,'Trung bình từng ngày trong khung 16:00–19:00' if j==3 else 'Hiệu cuối tuần trừ ngày thường khi bỏ từng ngày',
             '16 ngày thường và 8 ngày cuối tuần · mỗi điểm là một ngày' if j==3 else 'Trục ngang là ngày bị bỏ · nét đứt là hiệu đủ 24 ngày')
    fig,ax = new(1)
    v = t['lags'].query("route=='all'")
    for c,name,data in [(BLUE,'Gộp',v.pearson),(TEAL,'Trừ trung bình phiên',v.centered),
                          (GOLD,'Loại xu hướng giờ rồi trừ trung bình phiên',t['lag_adjusted'].centered)]:
        ax.plot(v.lag_minutes,data,'o-',label=name,c=c,lw=2)
    ax.set_xticks(v.lag_minutes)
    ax.set_ylim(0,1)
    ax.set_ylabel('Tương quan Pearson của CI')
    ax.legend(fontsize=9)
    save(5,'Liên hệ giữa hai mốc CI giảm theo độ trễ','Độ trễ (phút) · 8.218–9.573 cặp hợp lệ cùng ngày và hướng')
    fig,axes = new(h=5.2)
    labels = ref['routes'].set_index(R).label
    for ax,k,title in zip(axes,Y,['CI cao','Tốc độ thấp']):
        z = t['ranking'].query('metric==@k').set_index('route').loc[labels.index]
        idx = np.arange(12)
        ax.hlines(idx,z.low,z.high,lw=4,color='#9fc4d0')
        ax.scatter(z['rank'],idx,c=BLUE,zorder=3)
        ax.set_xticks(range(1,13))
        ax.set_yticks(idx,labels.values if k=='CI' else [])
        ax.invert_yaxis()
        ax.set_title(title)
    save(6,'Vị trí 12 hướng theo trung bình cân bằng ngày','Hạng 1 là bất lợi nhất · đoạn ngang là phân vị 2,5–97,5% hạng qua 10.000 mẫu ngày')
    fig,axes = new()
    for ax,k,unit in zip(axes,Y,units):
        z = t['retention'].query('metric==@k')
        bars = ax.bar(['Có giá trị','Đủ theo biến','Đủ cả ba'],z.n,color=[BLUE,TEAL,GOLD])
        ax.bar_label(bars,padding=3)
        ax.set_title(unit)
        ax.set_ylim(0,11500)
        ax.set_ylabel('Số quan sát giữ lại')
    save(7,'Thu hẹp mẫu khi yêu cầu đủ 37 mốc mỗi hướng trong ngày','Trong 288 hướng-ngày chỉ 60 có đủ cả ba chỉ tiêu')
    fig,ax = new(1)
    z = t['infra'].query("omit=='none'")
    mat = z.pivot(index='first',columns='second',values=['pearson','spearman'])
    im = ax.imshow(mat,cmap='RdBu_r',vmin=-1,vmax=1,aspect='auto')
    ax.set_yticks(range(6),['Số nút giao','Nút giao/km','Số làn trung bình','Chiều dài','Số đèn','Đèn/km'])
    ax.set_xticks(range(4),['r · CI','r · Tốc độ','ρ · CI','ρ · Tốc độ'])
    for (i,j),v in np.ndenumerate(mat.values):
        ax.text(j,i,f'{v:.2f}',ha='center',va='center',color='white' if abs(v)>.55 else 'black')
    fig.colorbar(im,ax=ax)
    save(8,'Hạ tầng và giao thông  ·  phân tích khám phá','12 hướng thuộc 8 đường · r Pearson và ρ Spearman trên trung bình cân bằng ngày')
