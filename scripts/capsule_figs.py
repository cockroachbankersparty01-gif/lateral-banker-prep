N="#1f3b73";O="#f2a33a";R="#d7261e";G="#1a8f5a";L="#eef2fa";T="#1b2333";M="#5b6478"
def box(x,y,w,h,fill,stroke,r=10): return f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{r}' fill='{fill}' stroke='{stroke}' stroke-width='2'/>"
def txt(x,y,s,size=13,wt=600,col=T,anchor="middle"): return f"<text x='{x}' y='{y}' font-size='{size}' font-weight='{wt}' fill='{col}' text-anchor='{anchor}' font-family='I'>{s}</text>"
def arrow(x1,y1,x2,y2,col=N): return f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{col}' stroke-width='2.5' marker-end='url(#a{col[1:]})'/>"
def defs(*cols): return "<defs>"+"".join(f"<marker id='a{c[1:]}' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' orient='auto'><path d='M0 0L10 5L0 10z' fill='{c}'/></marker>" for c in cols)+"</defs>"
def svg(w,h,body,cap): return f"<figure><svg viewBox='0 0 {w} {h}' width='100%'>{body}</svg><figcaption>{cap}</figcaption></figure>"

def stages():
    b=defs(N)
    items=[("💵","Placement","Cash enters banks:","deposits, instruments",O),("🔀","Layering","Moved through many","accounts & entities",N),("🏠","Integration","Returns as 'clean'","property, business income",G)]
    for i,(ic,h,l1,l2,c) in enumerate(items):
        x=10+i*170
        b+=box(x,20,150,120,"#fff",c)+txt(x+75,58,ic,26,400)+txt(x+75,85,h,15,800,c)+txt(x+75,106,l1,11,400,M)+txt(x+75,121,l2,11,400,M)
        if i<2:b+=arrow(x+152,80,x+168,80)
    return svg(510,150,b,"Figure 1 – The three stages of money laundering")
def mule():
    b=defs(R,N)
    b+=box(5,30,110,70,"#fff5f4",R)+txt(60,58,"😟 Victim",13,700,R)+txt(60,78,"scammed / fake",10,400,M)+txt(60,91,"job, 'digital arrest'",10,400,M)
    b+=arrow(117,65,153,65,R)
    b+=box(155,20,130,90,"#fff",R)+txt(220,48,"🧑 Mule account",13,800,R)+txt(220,68,"own account / UPI",10,400,M)+txt(220,81,"lent for commission",10,400,M)+txt(220,94,"or used unknowingly",10,400,M)
    b+=arrow(287,65,323,65,R)
    for k,(yy,t) in enumerate([(18,"Account B"),(52,"Account C"),(86,"Account D")]):
        b+=box(325,yy,85,26,L,N,6)+txt(367,yy+17,t,10,600,N)
    b+=txt(367,128,"layering",10,600,M)
    b+=arrow(412,65,438,65,R)
    b+=box(440,30,95,70,"#fff5f4",R)+txt(487,58,"💰 Cash-out",12,800,R)+txt(487,77,"ATM / crypto /",10,400,M)+txt(487,90,"hawala",10,400,M)
    b+=box(5,145,530,58,"#fffaf0",O,8)+txt(15,165,"🚩 Red flags banks watch for:",11,800,T,"start")
    b+=txt(15,182,"many credits from strangers → quick transfers out · balance near zero · dormant account suddenly active",9.5,400,M,"start")
    b+=txt(15,196,"activity not matching profile · many devices/locations · accounts opened via agents for students or elderly",9.5,400,M,"start")
    return svg(540,210,b,"Figure 2 – How a money mule account moves fraud money")
def pillars():
    b=box(10,10,500,34,N,N,8)+txt(260,32,"Bank's KYC Policy (approved by the Board)",13,800,"#fff")
    items=[("Customer","Acceptance Policy","no anonymous or","fictitious accounts"),("Risk","Management","low / medium / high","risk categories"),("Customer","Identification","OVDs, e-KYC,","V-CIP, CKYCR"),("Monitoring of","Transactions","alerts, thresholds,","STR / CTR")]
    for i,(a,c,d,e) in enumerate(items):
        x=14+i*124
        b+=box(x,54,116,104,L,N,6)+txt(x+58,80,a,12,800,N)+txt(x+58,96,c,12,800,N)+txt(x+58,122,d,10,400,M)+txt(x+58,136,e,10,400,M)
    b+=box(10,166,500,10,O,O,3)
    return svg(520,182,b,"Figure 3 – The four pillars of KYC")
def risk():
    b=""
    rows=[("High risk","PEPs, non-face-to-face high value, complex structures","Re-KYC every 2 years · EDD",R,200),("Medium risk","Moderate value or exposure","Re-KYC every 8 years",O,320),("Low risk","Salaried, pensioners, small balances","Re-KYC every 10 years",G,440)]
    for i,(h,d,k,c,w) in enumerate(rows):
        y=10+i*52;x=260-w/2
        b+=f"<polygon points='{x},{y+46} {x+w},{y+46} {x+w-30 if i==0 else x+w-25},{y} {x+30 if i==0 else x+25},{y}' fill='{c}' opacity='.9'/>" if False else box(x,y,w,44,c,c,6)
        b+=txt(260,y+19,h,13,800,"#fff")+txt(260,y+35,k,10.5,600,"#fff")
    b+=txt(260,176,"CDD for everyone · Enhanced Due Diligence for high risk · simplified measures may apply to low risk",9.5,400,M)
    return svg(520,184,b,"Figure 4 – Risk categories and how often KYC is updated")
def fiu():
    b=defs(N)
    b+=box(190,10,140,40,N,N,8)+txt(260,35,"FIU-IND (FINGate)",13,800,"#fff")
    items=[("CTR","Cash > ₹10 lakh","by 15th of next month"),("STR","Any suspicious txn","within 7 working days"),("CBWTR","Wire > ₹5 lakh","by 15th of next month"),("CCR / NTR","Fake notes; NPO > ₹10 L","by 15th of next month")]
    for i,(a,c,d) in enumerate(items):
        x=8+i*128
        b+=box(x,90,120,72,"#fff",O,8)+txt(x+60,112,a,13,800,N)+txt(x+60,130,c,9.5,400,M)+txt(x+60,146,d,9.5,600,R)
        b+=arrow(x+60,88,260+(i-1.5)*40,54)
    b+=txt(260,182,"Records kept 5 years · Principal Officer reports · Designated Director ensures compliance",9.5,400,M)
    return svg(520,190,b,"Figure 5 – What banks report to FIU-IND, and when")
def hold():
    b=defs(N)
    pts=[("Day 0","Hold placed","customer told"),("+7 days","Customer","explains"),("+7 days","Bank removes hold","or reports to police"),("30 days","No order from","police / authority"),("Day 31","Hold removed","after EDD")]
    b+=f"<line x1='65' y1='60' x2='465' y2='60' stroke='{N}' stroke-width='3'/>"
    for i,(d,a,c) in enumerate(pts):
        x=65+i*100
        b+=f"<circle cx='{x}' cy='60' r='9' fill='{O if i<4 else G}' stroke='#fff' stroke-width='2'/>"+txt(x,38,d,11,800,N)+txt(x,88,a,10,600,T)+txt(x,102,c,9,400,M)
    b+=txt(265,124,"Only for highly suspicious accounts (mules, fraud proceeds, terror funds)",9,400,M)+txt(265,137,"Senior approval · records kept 5 years · applies from 1 July 2027",9,400,M)
    return svg(530,145,b,"Figure 6 – RBI debit-hold procedure (KYC amendment, 27 Nov 2026)")

def mdr():
    b=""
    rows=[("Up to ₹2,000","Zero MDR",G,"over 95% of merchant payments"),("Above ₹2,000","0.4% (proposed)",O,"e.g. ₹10,000 → ₹40 paid by merchant"),("₹75,000 and above","capped at ₹300",R,"cap binds from here")]
    for i,(a,c,col,d) in enumerate(rows):
        y=10+i*44
        b+=box(10,y,150,36,col,col,6)+txt(85,y+23,a,12,800,"#fff")+txt(175,y+16,c,12,800,col,"start")+txt(175,y+31,d,9.5,400,M,"start")
    b+=box(370,10,150,124,L,N,8)+txt(445,30,"Exempt / special",11,800,N)
    for j,t in enumerate(["P2P: free","Small merchant ≤ ₹1 L/mo: 0","Rail, telecom, fuel,","insurance: flat ₹5","MF, securities: 0.02%","RuPay credit: card rules"]):
        b+=txt(445,50+j*14,t,9.2,400 if j not in (2,3) else 400,T)
    b+=box(10,144,510,26,"#fff5f4",R,6)+txt(265,161,"Status: deferred on 13 Oct 2026 and still on hold (22 Dec 2026) – UPI is zero MDR today",10,800,R)
    return svg(530,176,b,"Figure – Proposed UPI MDR framework (NPCI, 15 Sep 2026)")
def erupee():
    b=defs(N)
    b+=box(185,8,160,38,N,N,8)+txt(265,32,"RBI issues e₹ (legal tender)",12,800,"#fff")
    b+=box(15,82,230,92,L,N,8)+txt(130,102,"e₹-W  Wholesale",13,800,N)
    for j,t in enumerate(["from 1 Nov 2022","banks, primary dealers","G-sec trades, call money,","tokenised deposits / bonds"]):
        b+=txt(130,120+j*14,t,9.5,400,M)
    b+=box(285,82,230,92,"#fffaf0",O,8)+txt(400,102,"e₹-R  Retail",13,800,O)
    for j,t in enumerate(["from 1 Dec 2022 · 19 wallet banks","pay by UPI QR · offline transfers","programmable: subsidy tokens","no interest · like digital cash"]):
        b+=txt(400,120+j*14,t,9.5,400,M)
    b+=arrow(230,48,130,80)+arrow(300,48,400,80)
    b+=txt(265,192,"Still a pilot · retail e₹ in circulation ₹771.66 crore (31 Mar 2026) · cross-border pilots planned 2026-27",9,400,M)
    return svg(530,200,b,"Figure – The digital rupee: wholesale and retail")
def tat():
    b=""
    pts=[("Txn fails","money debited",R),("Reversal due","within the TAT",O),("Not reversed?","₹100 / day",G),("No complaint","needed – auto",N)]
    b+=f"<line x1='70' y1='40' x2='460' y2='40' stroke='{N}' stroke-width='3'/>"
    for i,(a,c,col) in enumerate(pts):
        x=70+i*130
        b+=f"<circle cx='{x}' cy='40' r='9' fill='{col}' stroke='#fff' stroke-width='2'/>"+txt(x,68,a,11,800,col)+txt(x,83,c,9.5,400,M)
    b+=txt(265,108,"UPI · IMPS · ATM · cards · AePS · NACH · prepaid – Customer Protection Directions, 24 Dec 2026",9,400,M)
    return svg(530,116,b,"Figure – Failed transactions: automatic compensation")

def kin():
    b=defs(N)
    steps=[("1","Customer gives","14-digit KIN",N),("2","Bank downloads","record from CKYCR",N),("3","No fresh documents","(unless 4 cases*)",G),("4","Changes uploaded","within 7 days",O)]
    for i,(n,a,c,col) in enumerate(steps):
        x=10+i*130
        b+=box(x,14,116,70,"#fff",col,8)+txt(x+58,38,n,15,800,col)+txt(x+58,56,a,10,600,T)+txt(x+58,71,c,9.5,400,M)
        if i<3: b+=arrow(x+118,49,x+128,49)
    b+=txt(265,104,"*details changed · current address to verify · identity/address check (e.g. EDD) · document validity lapsed",8.6,400,M)
    return svg(530,112,b,"Figure – Opening an account with the KYC Identifier (CKYCR, run by CERSAI)")

FIGS={'topic-kyc':{"Account opening with the KYC Identifier (KIN)":kin(),"Money laundering – three stages":stages(),"Money mule":mule(),"Four pillars of a bank's KYC policy":pillars(),"Risk categorisation, CDD and EDD":risk(),"How often KYC must be updated":"","Other reports: CCR, NTR, CBWTR":fiu(),"Debit hold SOP for highly suspicious accounts – from 1 July 2027":hold()},
 'topic-digital':{"Proposed 0.4% MDR on UPI merchant payments above ₹2,000":mdr(),"Digital rupee (e₹) – India's CBDC":erupee(),"₹100 a day automatic compensation for delayed reversal of failed transactions":tat()}}
