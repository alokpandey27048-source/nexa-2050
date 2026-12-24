// Every service has a page. kind: calc (live calculator), pay (debits demo balance, card cashback),
// req (saved request the owner approves), go (opens a banking screen).
const P=Math.pow;
const emi=(p,r,y)=>{r/=1200;const n=y*12;return r?p*r*P(1+r,n)/(P(1+r,n)-1):p/n};
const loan=(p,r,y)=>[['Monthly EMI',emi(p,r,y)],['Total interest',emi(p,r,y)*y*12-p],['Total payment',emi(p,r,y)*y*12]];
const sip=(m,r,y)=>{r/=1200;const n=y*12;return r?m*(P(1+r,n)-1)/r*(1+r):m*n};
const grow=(inv,val)=>[['Invested',inv],['Gain',val-inv],['Maturity value',val]];
const CALC={
'EMI Calculator':['Loan amount:500000,Interest % per year:10,Years:5',loan],
'Home Loan EMI':['Loan amount:3000000,Interest % per year:8.5,Years:20',loan],
'Car Loan EMI':['Loan amount:800000,Interest % per year:9.5,Years:7',loan],
'Bike Loan EMI':['Loan amount:100000,Interest % per year:11,Years:3',loan],
'Education Loan EMI':['Loan amount:700000,Interest % per year:10.5,Years:10',loan],
'Personal Loan EMI':['Loan amount:200000,Interest % per year:14,Years:3',loan],
'Gold Loan EMI':['Loan amount:100000,Interest % per year:11,Years:1',loan],
'Business Loan EMI':['Loan amount:1000000,Interest % per year:13,Years:5',loan],
'Loan Eligibility':['Monthly income:60000,Existing EMI:5000,Interest % per year:10,Years:10',(i,e,r,y)=>{const m=Math.max(0,i*.5-e),k=emi(1,r,y);return[['Affordable EMI',m],['Loan you may get',m/k]]}],
'Loan Prepayment Saver':['Outstanding loan:1000000,Interest % per year:10,Years left:10,Prepay now:100000',(p,r,y,x)=>[['Interest saved (same tenure)',loan(p,r,y)[1][1]-loan(Math.max(0,p-x),r,y)[1][1]],['New EMI',emi(Math.max(0,p-x),r,y)]]],
'SIP Calculator':['Monthly amount:5000,Return % per year:12,Years:10',(m,r,y)=>grow(m*y*12,sip(m,r,y))],
'Lumpsum Calculator':['Amount:100000,Return % per year:12,Years:10',(p,r,y)=>grow(p,p*P(1+r/100,y))],
'FD Calculator':['Deposit:100000,Interest % per year:7,Years:3',(p,r,y)=>grow(p,p*P(1+r/400,4*y))],
'RD Calculator':['Monthly deposit:3000,Interest % per year:6.8,Years:3',(m,r,y)=>grow(m*y*12,sip(m,r,y))],
'PPF Calculator':['Yearly deposit:100000,Interest % per year:7.1,Years:15',(a,r,y)=>{let v=0;for(let i=0;i<y;i++)v=(v+a)*(1+r/100);return grow(a*y,v)}],
'NPS Estimator':['Monthly amount:5000,Return % per year:10,Years:25',(m,r,y)=>[...grow(m*y*12,sip(m,r,y)),['Monthly pension (approx)',sip(m,r,y)*.4*.06/12]]],
'Retirement Planner':['Monthly expense today:30000,Inflation %:6,Years to retire:25',(e,i,y)=>{const f=e*P(1+i/100,y);return[['Monthly expense then',f],['Corpus needed (25x yearly)',f*12*25]]}],
'SWP Planner':['Corpus:1000000,Monthly withdrawal:8000,Return % per year:8',(c,w,r)=>{let n=0;while(c>0&&n<1200){c=c*(1+r/1200)-w;n++}return[['Money lasts (years)',n>=1200?100:n/12,1]]}],
'Goal SIP Planner':['Target amount:1000000,Return % per year:12,Years:5',(t,r,y)=>[['Monthly SIP needed',t/sip(1,r,y)]]],
'Inflation Calculator':['Price today:1000,Inflation %:6,Years:10',(p,i,y)=>[['Future price',p*P(1+i/100,y)]]],
'CAGR Calculator':['Start value:100000,End value:200000,Years:5',(a,b,y)=>[['CAGR %',(P(b/a,1/y)-1)*100,1]]],
'ROI Calculator':['Invested:50000,Returned:65000',(a,b)=>[['Profit',b-a],['ROI %',(b-a)/a*100,1]]],
'Compound Interest':['Principal:10000,Rate % per year:8,Years:5',(p,r,y)=>grow(p,p*P(1+r/100,y))],
'Simple Interest':['Principal:10000,Rate % per year:8,Years:5',(p,r,y)=>grow(p,p+p*r*y/100)],
'GST Calculator':['Amount:1000,GST %:18',(a,g)=>[['GST',a*g/100],['Total with GST',a+a*g/100]]],
'Discount Calculator':['Price:2000,Discount %:15',(a,d)=>[['You save',a*d/100],['You pay',a-a*d/100]]],
'Split the Bill':['Total bill:2400,People:4,Tip %:5',(t,n,p)=>[['Each person pays',t*(1+p/100)/Math.max(1,n)]]],
'Salary Breakup':['Yearly CTC:600000',c=>[['Monthly gross',c/12],['Basic (40%)',c*.4/12],['HRA (20%)',c*.2/12]]],
'Budget 50-30-20':['Monthly income:50000',i=>[['Needs',i*.5],['Wants',i*.3],['Savings',i*.2]]],
'Emergency Fund':['Monthly expense:25000,Months to cover:6',(e,m)=>[['Fund needed',e*m]]],
'Credit Card Interest':['Unpaid amount:20000,Interest % per month:3.5,Months:6',(p,r,m)=>[['Interest',p*(P(1+r/100,m)-1)],['Total due',p*P(1+r/100,m)]]],
'Net Worth':['Savings:200000,Investments:300000,Property:0,Loans:100000',(a,b,c,d)=>[['Net worth',a+b+c-d]]],
'Percentage Calculator':['Value:450,Out of:600',(a,b)=>[['Percentage %',a/b*100,1]]],
'Break-even Calculator':['Fixed cost:50000,Price per unit:100,Cost per unit:60',(f,p,c)=>[['Units to sell',p>c?Math.ceil(f/(p-c)):0,1]]]};
const PAY='Mobile Recharge,Electricity Bill,Water Bill,Gas Bill,LPG Cylinder,Broadband Bill,Landline Bill,DTH Recharge,Cable TV,FASTag Recharge,Metro Card,Bus Ticket,Train Ticket,Flight Ticket,Hotel Booking,Movie Ticket,School Fee,College Fee,Exam Fee,Insurance Premium,Loan Instalment,Municipal Tax,House Rent,Society Maintenance,Credit Card Bill,Donation,Subscription,Gym Fee,Hospital Bill,Parking Fee'.split(',');
const REQ='Cheque Book,Stop Cheque,Passbook Print,New Debit Card,Card Replacement,Card Limit Change,Address Change,Mobile Number Change,Email Change,Nominee Add,Name Correction,KYC Review (demo),Account Statement by Mail,Interest Certificate,Balance Certificate,Savings Account Upgrade,Current Account,Joint Account,Fixed Deposit Opening,Recurring Deposit Opening,Home Loan Enquiry,Car Loan Enquiry,Education Loan Enquiry,Personal Loan Enquiry,Gold Loan Enquiry,Locker Booking,Demand Draft,Standing Instruction,Auto Bill Pay,Dispute a Transaction,Report Fraud,Account Closure,Relationship Manager,Doorstep Banking,Insurance Enquiry'.split(',');
const GO=[['Deposit Money','money'],['Withdraw Money','money'],['Transfer Money','money'],['Scan my QR','qr'],['Transaction History','history'],['Download Statement','history'],['Transaction Receipts','history'],['Spending Analytics','insights'],['Live Gold and Silver','insights'],['Currency Converter','insights'],['Foreign Exchange Rates','insights'],['My Card','card'],['Freeze or Unfreeze Card','card'],['Upgrade Card','card'],['Savings Goals','goals'],['Change Password','security'],['Security Alerts','alerts'],['Website Feedback','feedback'],['AI Support Chat','ai']];
const SERVICES=[...GO.map(x=>({n:x[0],cat:'Banking',kind:'go',to:x[1]})),
...Object.keys(CALC).map(n=>({n,cat:'Calculators',kind:'calc'})),
...PAY.map(n=>({n,cat:'Payments',kind:'pay'})),
...REQ.map(n=>({n,cat:'Requests',kind:'req'}))];
