# June 2026 estimation of the 40-channel two-kernel Hawkes model whose matrices are drawn in Figure 8
# (Figure 8 itself reads the saved estimates in data/tables/figure_inputs/hawkes_k40/).
# Repository copy of 3_анализ_код/1_хоукс/hawkes_em2.py; only the path block changed.
# Run from the repository root: python -I code/analysis/june2026_hawkes40/hawkes_em2.py 40 all
#!/usr/bin/env python3
"""Multivariate Hawkes v2: CB external kernel (Rambaldi 2014) + two-timescale
(fast co-bursting / slow diffusion) excitation, EM-estimated.

lambda_a(t) = mu_a
            + sum_b alpha^f_ab * R^f_b(t)          # fast self/cross-excitation (co-bursting)
            + sum_b alpha^s_ab * R^s_b(t)          # slow self/cross-excitation (diffusion)
            + gamma_a * C(t)                        # external CB-meeting kernel (exogenous)
R^c_b(t) = sum_{j in b, t_j<t} beta_c exp(-beta_c (t-t_j))     (int kernel = alpha)
C(t)     = sum_{l: m_l<t} beta_cb exp(-beta_cb (t-m_l))       (meetings m_l)

=> branching matrices G^f=alpha^f, G^s=alpha^s ; eta_total=rho(alpha^f+alpha^s),
   eta_slow=rho(alpha^s). exo = mu + CB ; endo = fast+slow.
Outputs honest eta, exo/endo daily series (mu / CB / fast / slow), slow influence
matrix + centralities, H1 (influence vs subscribers), KS goodness-of-fit.

Usage: python3 hawkes_em2.py [K] [theme] [hl_fast_d] [hl_slow_d] [hl_cb_d]
"""
# repository: paths. The June 2026 inputs (events_full.parquet: identifiers, times and labels of the relevant
# posts, no texts; meetings.json) are released in data/tables/figure_inputs/hawkes_k40/; outputs go to outputs/hawkes_k40/.
import pathlib as _pl
_REPO = _pl.Path(__file__).resolve().parents[3]
DATA = str(_REPO / "data" / "tables" / "figure_inputs" / "hawkes_k40")
HAWKES_V2 = str(_REPO / "outputs" / "hawkes_k40"); _pl.Path(HAWKES_V2).mkdir(parents=True, exist_ok=True)
import sys, json, numpy as np, pandas as pd
from scipy.stats import kstest, spearmanr

K     = int(sys.argv[1]) if len(sys.argv) > 1 else 30
THEME = sys.argv[2] if len(sys.argv) > 2 else "all"
HL_F  = float(sys.argv[3]) if len(sys.argv) > 3 else 2/24      # fast half-life: 2h
HL_S  = float(sys.argv[4]) if len(sys.argv) > 4 else 5.0       # slow half-life: 5d
HL_CB = float(sys.argv[5]) if len(sys.argv) > 5 else 1.5       # CB kernel half-life: 1.5d
BASE  = DATA

ev = pd.read_parquet(f"{DATA}/events_full.parquet").sort_values("t_days").reset_index(drop=True)
if THEME != "all":
    ev = ev[ev["pred_"+THEME] == 1].sort_values("t_days").reset_index(drop=True)
top = ev["channel_name"].value_counts().head(K).index.tolist()
ev = ev[ev["channel_name"].isin(top)].sort_values("t_days").reset_index(drop=True)
chans = sorted(ev["channel_name"].unique().tolist()); D=len(chans)
cidx={c:i for i,c in enumerate(chans)}
c = ev["channel_name"].map(cidx).to_numpy()
t = ev["t_days"].to_numpy(float)
N=len(t); T=t.max()+1e-6
Nb=np.bincount(c,minlength=D).astype(float)

meetings = np.array(sorted(pd.to_datetime(json.load(open(f"{DATA}/meetings.json")))))
m0 = pd.to_datetime(ev["dt_naive"]).min()
mdays = np.array([(pd.Timestamp(m)-m0).total_seconds()/86400 for m in meetings])
mdays = mdays[(mdays>=-1)&(mdays<=T+1)]
bf=np.log(2)/HL_F; bs=np.log(2)/HL_S; bcb=np.log(2)/HL_CB

def cb_excit(tk):                       # C(tk)
    d=tk-mdays; d=d[d>0]
    return float((bcb*np.exp(-bcb*d)).sum()) if len(d) else 0.0
def cb_compensator(tk):                 # integral of CB kernel up to tk (per unit gamma)
    d=tk-mdays; d=d[d>0]
    return float((1-np.exp(-bcb*d)).sum()) if len(d) else 0.0
CB   = np.array([cb_excit(tk) for tk in t])
CBcomp_T = cb_compensator(T)

print(f"[{THEME}] D={D} N={N} T={T:.1f}d | meetings in-window={len(mdays)} | HL fast/slow/cb={HL_F:.3f}/{HL_S}/{HL_CB}d")

mu = 0.6*Nb/T
af = 0.02*np.ones((D,D))+0.05*np.eye(D)
as_= 0.02*np.ones((D,D))+0.05*np.eye(D)
gamma = np.full(D, 0.5)

def em_pass(mu,af,as_,gamma,collect=False):
    Rf=np.zeros(D); Rs=np.zeros(D); Ncum=np.zeros(D)
    numf=np.zeros((D,D)); nums=np.zeros((D,D)); munum=np.zeros(D); gnum=np.zeros(D)
    prev=0.0
    bg=np.zeros(N) if collect else None
    pcbv=np.zeros(N) if collect else None
    pf_tot=np.zeros(N) if collect else None
    ps_tot=np.zeros(N) if collect else None
    comp=[[] for _ in range(D)] if collect else None
    for k in range(N):
        dt=t[k]-prev
        if dt>0:
            Rf*=np.exp(-bf*dt); Rs*=np.exp(-bs*dt); prev=t[k]
        ci=c[k]
        cf=af[ci]*Rf; cs=as_[ci]*Rs; cbk=gamma[ci]*CB[k]
        lam=mu[ci]+cf.sum()+cs.sum()+cbk
        if lam<=0: lam=1e-12
        munum[ci]+=mu[ci]/lam
        gnum[ci]+=cbk/lam
        numf[ci]+=cf/lam; nums[ci]+=cs/lam
        if collect:
            bg[k]=mu[ci]/lam; pcbv[k]=cbk/lam; pf_tot[k]=cf.sum()/lam; ps_tot[k]=cs.sum()/lam
            comp[ci].append(mu[ci]*t[k]
                            + (af[ci]*(Ncum-Rf/bf)).sum()
                            + (as_[ci]*(Ncum-Rs/bs)).sum()
                            + gamma[ci]*cb_compensator(t[k]))
        Rf[ci]+=bf; Rs[ci]+=bs; Ncum[ci]+=1.0
    return munum,numf,nums,gnum,bg,pcbv,pf_tot,ps_tot,comp

for it in range(120):
    munum,numf,nums,gnum,_,_,_,_,_=em_pass(mu,af,as_,gamma)
    mu_n=munum/T
    den=Nb.copy(); den[den==0]=1.0
    af_n=numf/den[None,:]; as_n=nums/den[None,:]
    g_n=gnum/max(CBcomp_T,1e-9)
    d=max(abs(mu_n-mu).max(),abs(af_n-af).max(),abs(as_n-as_).max(),abs(g_n-gamma).max())
    mu,af,as_,gamma=np.maximum(mu_n,1e-9),np.maximum(af_n,0),np.maximum(as_n,0),np.maximum(g_n,0)
    if it%15==0 or d<1e-5:
        et=float(np.abs(np.linalg.eigvals(af+as_)).max()); es=float(np.abs(np.linalg.eigvals(as_)).max())
        print(f"  it{it:3d} eta_tot={et:.3f} eta_slow={es:.3f} delta={d:.2e}")
    if d<1e-5: break

eta_tot=float(np.abs(np.linalg.eigvals(af+as_)).max())
eta_slow=float(np.abs(np.linalg.eigvals(as_)).max())
eta_fast=float(np.abs(np.linalg.eigvals(af)).max())
_,_,_,_,bg,pcbv,pf_tot,ps_tot,comp=em_pass(mu,af,as_,gamma,collect=True)
exo_bg=float(bg.mean()); exo_cb=float(pcbv.mean()); endo_f=float(pf_tot.mean()); endo_s=float(ps_tot.mean())

# goodness of fit
ks=[]
for i in range(D):
    ce=np.array(comp[i])
    if len(ce)>=30:
        dd=np.diff(np.sort(ce)); dd=dd[dd>0]
        if len(dd)>=20:
            st,p=kstest(dd,"expon"); ks.append((chans[i],round(float(p),3)))
ks_pass=sum(1 for _,p in ks if p>0.05)

# influence from SLOW matrix (diffusion). out = column sums (source -> targets)
out_s=as_.sum(axis=0); in_s=as_.sum(axis=1)
out_f=af.sum(axis=0)
w,v=np.linalg.eig(as_.T); evec=np.abs(v[:,np.argmax(w.real)].real); evec/= (evec.sum()+1e-12)
subs=ev.groupby(ev["channel_name"].map(cidx))["subscriber_count"].first().reindex(range(D)).to_numpy()
views=ev.groupby(ev["channel_name"].map(cidx))["views"].mean().reindex(range(D)).fillna(0).to_numpy()
rank=pd.DataFrame({"channel":chans,"posts":Nb.astype(int),"subs":subs,"mean_views":views.round(0),
    "mu":mu.round(3),"out_slow":out_s.round(3),"out_fast":out_f.round(3),
    "in_slow":in_s.round(3),"gamma_cb":gamma.round(3),"eig_slow":evec.round(4)}).sort_values("out_slow",ascending=False)
m=np.isfinite(subs)
rho_sub=spearmanr(out_s[m],subs[m]); rho_post=spearmanr(out_s,Nb); rho_view=spearmanr(out_s,views)

# daily exo/endo decomposition
ev2=ev.copy(); ev2["day"]=ev2["t_days"].astype(int)
ev2["bg"]=bg; ev2["cb"]=pcbv; ev2["endo_f"]=pf_tot; ev2["endo_s"]=ps_tot
ev2["month"]=pd.to_datetime(ev2["dt_naive"]).dt.strftime("%Y-%m")
daily=ev2.groupby("day").agg(n=("bg","size"),bg=("bg","sum"),cb=("cb","sum"),
                             endo_f=("endo_f","sum"),endo_s=("endo_s","sum")).reset_index()
monthly=ev2.groupby("month").agg(n=("bg","size"),exo_bg=("bg","mean"),exo_cb=("cb","mean"),
                                 endo_fast=("endo_f","mean"),endo_slow=("endo_s","mean")).reset_index()

tag=f"{THEME}_2comp"
np.save(f"{HAWKES_V2}/h2_alpha_fast_{tag}.npy",af); np.save(f"{HAWKES_V2}/h2_alpha_slow_{tag}.npy",as_)
rank.to_csv(f"{HAWKES_V2}/h2_rank_{tag}.csv",index=False)
daily.to_csv(f"{HAWKES_V2}/h2_daily_{tag}.csv",index=False)
monthly.to_csv(f"{HAWKES_V2}/h2_monthly_{tag}.csv",index=False)
out={"theme":THEME,"K":D,"N":int(N),"T":round(float(T),1),
 "hl_fast_d":HL_F,"hl_slow_d":HL_S,"hl_cb_d":HL_CB,
 "eta_total":round(eta_tot,4),"eta_slow":round(eta_slow,4),"eta_fast":round(eta_fast,4),
 "exo_background":round(exo_bg,4),"exo_cb":round(exo_cb,4),
 "endo_fast":round(endo_f,4),"endo_slow":round(endo_s,4),
 "exo_total":round(exo_bg+exo_cb,4),"endo_total":round(endo_f+endo_s,4),
 "ks_tested":len(ks),"ks_pass":ks_pass,
 "H1_rho_outslow_vs_subs":[round(float(rho_sub.correlation),3),round(float(rho_sub.pvalue),4)],
 "H1_rho_outslow_vs_posts":[round(float(rho_post.correlation),3),round(float(rho_post.pvalue),4)],
 "H1_rho_outslow_vs_views":[round(float(rho_view.correlation),3),round(float(rho_view.pvalue),4)],
 "top10_slow_influence":rank.head(10)[["channel","posts","subs","out_slow","gamma_cb"]].to_dict("records")}
json.dump(out,open(f"{HAWKES_V2}/h2_summary_{tag}.json","w"),ensure_ascii=False,indent=1)
print("\n=== RESULT",THEME,"===")
print(json.dumps({k:v for k,v in out.items() if k!="top10_slow_influence"},ensure_ascii=False,indent=1))
print("\nTop-10 by SLOW (diffusion) influence:")
print(rank.head(10).to_string(index=False))
print(f"\nGOF: {ks_pass}/{len(ks)} channels pass KS(Exp1)")
print(f"H1 out_slow vs subscribers: rho={rho_sub.correlation:.3f} (p={rho_sub.pvalue:.3f})")
