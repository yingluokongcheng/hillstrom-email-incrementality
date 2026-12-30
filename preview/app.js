/* Interactive reading of an archived experiment. No live tracking or external dependencies. */
(function () {
  "use strict";
  const D = globalThis.HILLSTROM, M = globalThis.HillMetrics;
  const root = "https://github.com/yingluokongcheng/hillstrom-email-incrementality";
  const source = root + "/blob/34eb994c94c7de8988ea863c81cf529a13f7457f/";
  const $ = id => document.getElementById(id);
  const pages = ["overview", "design", "evidence", "decision", "regions"];
  const names = ["Overview", "Design", "Evidence", "Decision lab", "Regions"];
  const namesZh = ["总览", "实验设计", "统计证据", "投放决策", "地区探索"];
  const defaults = {n:"100000", cost:"0.02", margin:"15"};
  const state = {
    page:"overview", zh:false, unit:"ten", arm:0, region:"Rural", focus:"", threshold:10,
    base:0.01, delta:0.001, power:0.8, inputs:{...defaults}
  };
  const tr = (en, zh) => state.zh ? zh : en;
  const arm = i => [tr("Men’s email","男装邮件"),tr("Women’s email","女装邮件"),tr("No email","不发邮件")][i];
  const group = r => tr(r, {Urban:"城市",Suburban:"郊区",Rural:"农村"}[r]);
  const fmt = (x, dp=0) => x.toLocaleString("en-US",{minimumFractionDigits:dp,maximumFractionDigits:dp});
  const pp = () => tr("pp","个百分点");
  const sign = (v, d=1) => (v>0?"+":v<0?"−":"") + fmt(Math.abs(v),d);
  const pct = (n, d=4) => fmt(n*100,d)+"%";
  const prob = x => x<0.0001 ? x.toExponential(4).replace("e-"," × 10<sup>−")+"</sup>" : fmt(x,7);
  const usd = x => (x<0?"−":"")+"$"+(Math.abs(x)>0 && Math.abs(x)<0.005 ?
    Math.abs(x).toLocaleString("en-US",{maximumSignificantDigits:2}) : fmt(Math.abs(x),2));
  const rateDelta = x => sign(x*100,4)+" "+pp();
  const to10k = x => x*10000;
  const opening = () => D.benchmark*10000;
  const safe = s => String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const paths = {
    users:'<circle cx="9" cy="8" r="3.5"/><path d="M2 20v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2M16 5a3.5 3.5 0 0 1 0 6.5M18 14c2 0 4 2 4 4v2"/>',
    split:'<rect x="9" y="2" width="6" height="6" rx="1.2"/><rect x="2" y="16" width="6" height="6" rx="1.2"/><rect x="16" y="16" width="6" height="6" rx="1.2"/><path d="M12 8v4M5 16v-4h14v4"/>',
    calendar:'<rect x="3" y="4.5" width="18" height="16.5" rx="2.5"/><path d="M7 2v5M17 2v5M3 10h18M8 14h2M14 14h2M8 17h2"/>',
    arrow:'<path d="M4 12h16M13 5l7 7-7 7"/>',
    external:'<path d="M6 18 18 6M6 6h12v12"/>',
    mail:'<rect x="2" y="5" width="20" height="14" rx="2"/><path d="m3 6 9 7 9-7"/>',
    target:'<circle cx="11" cy="13" r="8.8"/><circle cx="11" cy="13" r="4.8"/><path d="m11 13 9-9M17 7V3l3-2v3h3l-2 3Z"/>',
    check:'<path d="m4 12 5 5L20 6"/>',
    note:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7v.3"/>',
    globe:'<circle cx="12" cy="12" r="9.3"/><ellipse cx="12" cy="12" rx="4" ry="9.3"/><path d="M3 12h18"/>',
    sliders:'<path d="M3 6h7M14 6h7M3 18h2M9 18h12M3 12h12M19 12h2"/><circle cx="12" cy="6" r="2"/><circle cx="7" cy="18" r="2"/><circle cx="17" cy="12" r="2"/>',
    reset:'<path d="M3 11a9 9 0 1 1 2 7M3 4v7h7"/>',
    code:'<path d="m7 6-6 6 6 6M17 6l6 6-6 6M14 3l-4 18"/>',
    down:'<path d="m5 9 7 7 7-7"/>',
    bars:'<path d="M3 3v18h18M8 16v-5M13 16V6M18 16v-7"/>',
    flag:'<path d="M5 22V3c5-4 9 4 15 0v11c-6 4-10-4-15 0"/>'
  };
  const icon = (key,size=18) => `<svg aria-hidden="true" class="icon" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${paths[key]}</svg>`;
  const out = (file, text) => `<a class="out" href="${file?source+file:root}" target="_blank" rel="noopener noreferrer">${text}${icon("external",14)}</a>`;
  const link = (page,label,cls="text-link",anchor="") => `<a data-route href="${route(page,anchor)}" class="${cls}">${label}${icon("arrow",17)}</a>`;
  const button = (kind,val,txt,pressed,cls="") => `<button type="button" class="${cls}" data-${kind}="${val}" aria-pressed="${pressed}">${txt}</button>`;
  const segments = (kind,arr,val,label) => `<div class="segments" role="group" aria-label="${label}">${arr.map(([k,t])=>button(kind,k,t,val===k)).join("")}</div>`;
  const details = (heading,body,id="") => `<details${id?' id="'+id+'"':""}><summary>${heading}${icon("down",16)}</summary><div class="detail-body">${body}</div></details>`;
  const foot = text => `<p class="fine">${text}</p>`;
  const brow = (text,kind="") => `<span class="brow ${kind}">${text}</span>`;
  const title = (tag,heading,dek,kind="") => `<div class="page-title">${brow(tag,kind)}<h1>${heading}</h1><p>${dek}</p></div>`;
  const notice = (text,kind="") => `<div class="callout ${kind}">${icon("note",19)}<div>${text}</div></div>`;
  const sources = (...items) => `<div class="sources">${icon("code",17)}<strong>${tr("Sources","核对来源")}</strong>${items.map(([p,en,zh])=>out(p,tr(en,zh))).join("")}</div>`;
  const go = (page,label,anchor="") => `<div class="go">${link(page,label,"cta",anchor)}</div>`;
  const srcPrimary = ["reports/primary_conversion.csv","Primary data","总体比较"];
  const srcStudy = ["docs/STUDY.md","Study design","研究设计"];
  const srcAudit = ["history/audit/reports/audit_results.json","Audit","数据审计"];
  const srcCode = ["scripts/analyze.py","Analysis code","分析代码"];
  const srcMethod = ["docs/EXECUTION_SCOPE.md","Validation history","验证记录"];
  const srcPlanning = ["history/audit/reports/scenario_required_n.csv","Sample sizes","样本量情景"];
  const srcPlan = ["config/plan.json","Original plan","原方案"];
  const srcRegions = ["reports/exploratory_regions.csv","Regional counts","地区计数"];
  const groupNote = () => tr("Men’s and women’s refer to merchandise, not recipient gender.","男装和女装指邮件推广的商品类别，不代表收件人性别。");

  function masthead(){
    return `<div class="wrap topbar">
      <a class="brand" data-route href="${route("overview")}" aria-label="${tr("Hillstrom overview","Hillstrom 总览")}">
        <svg aria-hidden="true" width="35" height="35" viewBox="0 0 36 36"><rect width="36" height="36" rx="10" fill="#5743cf"/><path d="m6 12 12 9 12-9v13a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2z" fill="#dcd8ff"/><path d="M6 12l12 9 12-9v-2H6z" fill="#fff"/><path d="M7 26l10-8a2 2 0 0 1 2 0l10 8" fill="white"/></svg>
        <span>Hillstrom</span>
      </a>
      <nav aria-label="${tr("Case sections","案例章节")}">${pages.map((p,i)=>`<a data-route href="${route(p)}" ${state.page===p?'aria-current="page"':""}>${tr(names[i],namesZh[i])}</a>`).join("")}</nav>
      <div class="utilities"><button type="button" class="lang" data-action="lang">${icon("globe",17)}${tr("中文","English")}</button>
      <a class="repo" href="${root}" aria-label="${tr("Source on GitHub","在 GitHub 查看源码")}" target="_blank" rel="noopener noreferrer">${icon("code",17)}<span>${tr("Source","源码")}</span></a></div>
    </div>`;
  }

  // All chart positions use the unrounded probabilities, independently of display units.
  function forest(rows,{regional=false,threshold=null,unit="ten",compact=false}={}){
    const lo=regional?-20:0, hi=regional?120:100;
    const pos=v=>100*(v-lo)/(hi-lo);
    const isPP=unit==="pp";
    const ticks=Array.from({length:(hi-lo)/20+1},(_,i)=>lo+20*i);
    const column=(value,cls)=>`<i aria-hidden="true" class="${cls}" style="left:${pos(value)}%"></i>`;
    const grid=()=>ticks.map(t=>column(t,t===0?"gridline zero":"gridline")).join("")+
      (threshold===null?"":column(threshold,"threshold"));
    const label = n=>isPP?fmt(n/100,1):fmt(n);
    const number = (v,plus=false) => (plus?sign:fmt)(v*(isPP?100:10000),isPP?4:1);
    const basis=isPP?tr("Percentage points","百分点"):tr("Per 10,000 assigned","每万次分配");
    const bounds=r=>`${number(r.ci_low)} ${tr("to","至")} ${number(r.ci_high)}`;
    const line=(r)=>{
      const i=r.treatment===D.primary[0].treatment?0:1;
      const name=arm(i), l=pos(to10k(r.ci_low)),h=pos(to10k(r.ci_high)),mid=pos(to10k(r.difference));
      const full=`${regional?group(r.region)+" · ":""}${name} · ${number(r.difference,true)} · ${bounds(r)} · ${basis}`;
      return `<div class="forest-row series-${i}" ${regional?'data-area="'+r.region+'"':""}>
        <div class="series-label"><span class="series-icon">${icon("mail",18)}</span><span>${name}</span></div>
        <div class="plot" aria-hidden="true">${grid()}<span class="segment" style="left:${l}%;width:${h-l}%"></span><span class="dot" style="left:${mid}%"></span></div>
        <div class="row-value"><strong>${number(r.difference,true)}</strong><small>${bounds(r)}</small></div>
        <div class="chart-tip" aria-hidden="true">${full}</div></div>`;
    };
    const axis=`<div class="axis" aria-hidden="true"><div></div><div class="plot">${ticks.map(t=>`<span style="left:${pos(t)}%">${label(t)}</span>`).join("")}</div><div></div></div>`;
    const key=`<div class="legend">
      <span><i class="key-dot"></i>${tr("Estimate","点估计")}</span><span><i class="key-line"></i>${regional?tr("95% interval","95% 区间"):tr("Adjusted 97.5% interval","校正后 97.5% 区间")}</span>
      ${threshold===null?`<span><i class="key-zero"></i>${tr("No effect","零效应")}</span>`:
      `<span><i class="key-dash"></i>${threshold===opening()?tr("Study benchmark","研究基准"):tr("Your threshold","情景门槛")} · ${isPP?fmt(threshold/100,2)+" "+pp():fmt(threshold)}</span>`}</div>`;
    const rowsHTML=regional?["Urban","Suburban","Rural"].map(r=>`<div class="area-group ${state.region===r?"selected":""}"><div class="area-heading"><button type="button" data-region="${r}" aria-label="${tr("Inspect "+r+" counts","查看"+group(r)+"计数")}" aria-pressed="${state.region===r}">${group(r)+icon("arrow",15)}</button></div>${rows.filter(v=>v.region===r).map(line).join("")}</div>`).join(""):rows.map(line).join("");
    return `<div class="forest ${regional?"regional":""} ${compact?"compact":""}" role="group" aria-label="${basis}">${rowsHTML}${axis}${key}</div>`;
  }

  const labels = () => tr("Additional purchasers per 10,000 assigned", "每万次分配预计新增购买人数");
  const units = () => segments("unit",[["ten",tr("Per 10,000","每万人")],["pp",tr("Percentage points","百分点")]],state.unit,tr("Display units","显示单位"));
  function chartBase(){
    return `<div class="chart-top"><div><h2>${tr("Incremental purchases","购买增量")}</h2>
      <p>${state.unit==="ten"?labels():tr("Purchase rate difference in percentage points","购买率之差，单位为百分点")} · ${tr("vs. no email","对比不发邮件")}</p></div>${units()}</div>
      ${forest(D.primary,{unit:state.unit,threshold:opening()})}`;
  }
  // A self-contained illustration of the study, with no third-party art or tracker.
  function illustration(){
    return `<svg class="hero-art" viewBox="0 0 390 222" aria-hidden="true" fill="none">
      <defs>
        <linearGradient id="back" x1="0" x2=".92" y2="1"><stop stop-color="#6045cf"/><stop offset="1" stop-color="#322184"/></linearGradient>
        <linearGradient id="wing" x1=".05" y1=".8" x2=".8" y2=".1"><stop stop-color="#5636cf"/><stop offset="1" stop-color="#9f8bff"/></linearGradient>
        <linearGradient id="front" x2=".88" y2=".18"><stop stop-color="#4b2dc0"/><stop offset="1" stop-color="#8365f4"/></linearGradient>
        <linearGradient id="paper" x1=".26" x2=".6" y2="1"><stop stop-color="white"/><stop offset="1" stop-color="#e1dcff"/></linearGradient>
        <radialGradient id="glow"><stop stop-color="#d5ceff"/><stop offset="1" stop-color="#eae8ff" stop-opacity=".03"/></radialGradient>
        <filter id="shadow" x="-.25" y="-.25" width="1.5" height="1.6"><feDropShadow dx="3" dy="9" stdDeviation="7" flood-color="#52358e" flood-opacity=".17"/></filter>
      </defs>
      <ellipse cx="203" cy="131" rx="192" ry="108" fill="url(#glow)"/>
      <ellipse cx="187" cy="193" rx="98" ry="10" fill="#6349b5" opacity=".08"/>
      <path d="M16 145c55 28 64-28 33-22-25 4 4 57 105 14S265 51 330 36" stroke="#8a7add" stroke-width="1.5" stroke-dasharray="4 5" stroke-linecap="round"/>
      <g transform="translate(98,13) rotate(-9,92,95)" filter="url(#shadow)">
        <path d="M4 74 85 14c6-4 11-4 16 0l80 60v100a9 9 0 0 1-9 9H13a9 9 0 0 1-9-9Z" fill="url(#back)"/>
        <rect x="22" y="28" width="140" height="135" rx="9" fill="url(#paper)" stroke="#d6ccff"/>
        <path d="M39 45h51M39 53h31" stroke="#cac6ec" stroke-width="4.8" stroke-linecap="round"/>
        <rect x="48" y="88" width="13" height="22" rx="2.5" fill="#c1b4ff"/>
        <rect x="70" y="79" width="13" height="31" rx="2.5" fill="#a18af7"/>
        <rect x="92" y="71" width="13" height="39" rx="2.5" fill="#7f65e3"/>
        <rect x="114" y="57" width="13" height="53" rx="2.5" fill="#5131c7"/>
        <path d="m4 74 91 64 86-64v100a9 9 0 0 1-9 9H13a9 9 0 0 1-9-9Z" fill="url(#wing)"/>
        <path d="m7 180 76-60q10-8 19-1l76 61q-3 3-8 3H15q-5 0-8-3Z" fill="url(#front)"/>
        <path d="m8 178 75-58q10-8 19-1l74 59" stroke="#bba6ff" stroke-width="1.5" opacity=".58"/>
      </g>
      <g transform="translate(260 120) rotate(10)" filter="url(#shadow)">
        <circle r="27" fill="#fff"/><circle r="22" fill="#ffbe4f"/>
        <path d="m-11 2 7 7L12-8" stroke="#583b1e" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"/>
      </g>
      <path d="m286 39 67-25-25 50-13-16-13 7 4-13Z" fill="#9683f1"/>
      <path d="m286 39 67-25-47 28Z" fill="#604bd1"/><path d="m302 55 4-13 47-28-38 34Z" fill="#d9d3ff"/>
      <path d="M73 44v19m-9-9h18m241 108v12m-6-6h12" stroke="#eb9d18" stroke-width="3" stroke-linecap="round"/>
      <path d="M217 11v11m-5-5h10m-153 166v9m-4-5h8" stroke="#907ce3" stroke-width="2.5" stroke-linecap="round"/>
      <circle cx="45" cy="81" r="3.5" fill="#b7abf9"/><circle cx="339" cy="91" r="3" fill="#b7abf9"/>
    </svg>`;
  }
  function overview(){
    const above=D.primary.filter(r=>r.ci_low>D.benchmark).length;
    return `<section class="hero">
      <div class="hero-text">${brow(tr("Email experiment","邮件营销实验"))}
        <h1>${tr("Did email marketing drive <br>incremental purchases?","营销邮件带来了<br>多少新增购买者？")}</h1>
        <p>${tr("Both email groups had higher two-week purchase rates than the control. Would the extra purchases cover the cost of sending?","两种邮件的两周购买率都高于对照组。扩大投放前，还要看新增购买能否覆盖触达成本。")}</p>
        <div class="facts">
          <span>${icon("users")}<b>${fmt(D.n_retained)}</b> ${tr("assignments","条分配记录")}</span>
          <span>${icon("split")}<b>3</b> ${tr("arms","个实验组别")}</span>
          <span>${icon("calendar")}<b>14</b> ${tr("days","天观察期")}</span>
        </div>
      </div>${illustration()}
    </section>
    <div class="overview-grid">
      <section class="card overview-chart">${chartBase()}
        <div class="chart-footer">${link("evidence",tr("Inspect the evidence","查看统计推断"))}<span>${tr("Two comparisons · Shared control","两项比较 · 共用对照")}</span></div>
      </section>
      <aside class="decision-aside">
        <div class="eyeline">${icon("target",19)}${tr("Decision brief","投放判断")}</div>
        <div class="fraction"><b>${above}</b><span>/ ${D.primary.length}</span></div>
        <h2>${tr("Both intervals clear the benchmark.","两组区间都高于研究基准。")}</h2>
        <p>${tr("The lower bound for women’s email is 12.8 per 10,000, just above the benchmark of 10. What if you need 20?","女装邮件的区间下限为每万次分配新增 12.8 人，略高于 10 人的基准。如果门槛提高到 20 人呢？")}</p>
        ${link("decision",tr("Test a business threshold","调整业务门槛"),"cta light")}
      </aside>
    </div>
    <div class="overview-intro">${icon("note",17)}<span>${tr("Historical Hillstrom study. The benchmark of 10 additional purchasers per 10,000 is hypothetical. Costs and margins were not recorded.","基于 Hillstrom 历史实验。每万次分配新增 10 位购买者是情景基准，原始数据没有记录触达成本或贡献利润。")} ${groupNote()}</span></div>
    <section class="explore">
      <h2>${tr("How strong is the evidence?","证据能支持哪些判断？")}</h2>
      <div class="tiles">${[
        ["design","split",tr("Review the design","检查实验设计"),tr("See who was counted and which effects this sample could detect.","查看分母、数据质量和样本能检测的效应。")],
        ["evidence","bars",tr("Read the intervals","解读置信区间"),tr("Compare absolute effects and see how two primary tests were handled.","查看绝对增量与两次主检验的多重比较校正。")],
        ["regions","flag",tr("Explore regional estimates","探索地区差异"),tr("Inspect all six estimates and the limits of regional targeting.","检查六个估计结果，以及分地区投放的证据局限。")]
      ].map(([page,glyph,name,txt])=>`<a data-route href="${route(page)}"><div>${icon(glyph,22)}${icon("arrow")}</div><h3>${name}</h3><p>${txt}</p></a>`).join("")}</div>
    </section>
    ${sources(["docs/BUSINESS_CASE.md","One-page brief","一页案例"],srcPrimary,srcStudy)}`;
  }

  function armValues(){
    const counts=D.primary.map(r=>[r.events_treatment,r.n_treatment]);
    counts.push([D.primary[0].events_control,D.primary[0].n_control]);
    return counts;
  }
  function allocation(){
    const counts=armValues(),[k,n]=counts[state.arm];
    const copy=state.arm===2?
      tr("Both comparisons reuse these same control records. The control is counted once in the sample total.","两项比较使用同一批对照记录。汇总总样本量时只计一次。"):
      tr(`Compared with ${fmt(counts[2][0])} purchasers among ${fmt(counts[2][1])} assigned to no email. The difference is ${rateDelta(D.primary[state.arm].difference)}.`,
        `对照组有 ${fmt(counts[2][1])} 条分配记录，其中 ${fmt(counts[2][0])} 条有购买，购买率差为 ${rateDelta(D.primary[state.arm].difference)}。`);
    return `<section class="card allocation">
      <div class="section-head"><h2>${tr("Who counted toward the purchase rate?","购买率的分母包括谁？")}</h2>
        <span class="tag">${tr("Historical assignments","历史分组记录")}</span></div>
      <p class="intro">${tr("Select an arm to see its denominator. All assigned records stay in the analysis, including non-visitors and zero spenders.","点选组别查看计算过程。所有分配记录都计入分母，包括没有访问或没有消费的记录。")}</p>
      <div class="arm-row" role="group" aria-label="${tr("Assigned group","实验组别")}">${counts.map(([v,total],i)=>button("arm",i,
        `<span class="arm-title">${icon(i===2?"users":"mail",19)}${arm(i)}</span>
         <strong>${pct(v/total)}</strong><span>${fmt(v)} / ${fmt(total)} ${tr("assigned","条记录")}</span>
         <span class="meter"><i style="width:${100*total/D.n_retained}%"></i></span>
         <small>${pct(total/D.n_retained,2)} ${tr("of assignments","占全部记录")}</small>`,i===state.arm,"arm-card series-"+i)).join("")}</div>
      <div class="allocation-detail" aria-live="polite"><strong>${arm(state.arm)} · ${fmt(k)} ÷ ${fmt(n)} = ${pct(k/n)}</strong><p>${copy}</p></div>
      ${foot(tr("The source describes randomized assignment and a two-week observation window. Each row is treated as an independent assignment. ","原始研究称分配是随机的，观察期为两周。分析假定每条记录代表一次独立分配。")+groupNote())}
    </section>`;
  }
  function planning(){
    const p=M.plan(D,state.base,state.delta,state.power);
    const powerReached=p.arms.filter(a=>a.power>=state.power).length;
    const powerNote=[
      tr("At the historical group sizes, neither comparison reaches the selected power. A larger effect can still be detectable.","按历史样本规模，两项比较都达不到选定的目标功效。更大的实际效应仍有机会被检出。"),
      tr("Only one comparison reaches the selected power. Plan for both comparisons before enrollment.","仅一项比较达到目标功效。招募前应确保样本量能支持两项比较。"),
      tr("Both comparisons reach the selected power under these assumptions. A smaller effect would be harder to detect.","在这组假设下，两项比较都达到目标功效。若实际提升更小，检测难度会增加。")
    ][powerReached];
    return `<section class="card planner" id="planning">
      <div class="section-head"><h2>${tr("What could this sample detect?","现有样本能检测多大的提升？")}</h2>${brow(tr("Planning scenarios","样本量情景"),"hypo")}</div>
      <p class="intro">${tr("The audit estimated the sample needed to detect lift above zero. A positive business hurdle requires a separate calculation.","原审计按检出相对零的提升来估算样本量。若要求增量超过正的业务门槛，需要另算样本量。")}</p>
      <div class="selectors">${[
        ["base",tr("Assumed baseline","假设基线购买率"),[0.005,0.01,0.02],v=>pct(v,1)],
        ["delta",tr("Target lift","目标增量"),[0.001,0.002,0.003],v=>sign(v*100,2)+tr(" pp"," 个百分点")],
        ["power",tr("Target power","目标功效"),[0.8,0.9],v=>pct(v,0)]
      ].map(([key,name,vs,render])=>`<div><strong>${name}</strong>${segments(key,vs.map(v=>[v,render(v)]),state[key],name)}</div>`).join("")}</div>
      <div class="plan-out" aria-live="polite">
        <div class="sample"><span>${tr("Required across 3 equal arms","三组等额分配所需总量")}</span><strong>≈ ${fmt(p.total)}</strong><span>${fmt(p.perArm)} ${tr("per arm","条 / 组")}</span></div>
        <div class="plan-matrix">
          <div><span>${tr("At the original sample size","原组别样本量下")}</span><strong>${tr("Power","功效")}</strong><strong>${tr("MDE","最小可检测效应")}</strong></div>
          ${p.arms.map((a,i)=>`<div><span>${arm(i)}</span><strong>${pct(a.power,2)}</strong><strong>${sign(a.mde*100,4)} ${pp()}</strong></div>`).join("")}
        </div>
      </div>
      <div class="sample-scale">${[[tr("Available","现有记录"),D.n_retained],[tr("Required","预计需要"),p.total]].map(([l,v])=>`<div><span>${l}</span><div class="meter"><i style="width:${100*v/Math.max(D.n_retained,p.total)}%"></i></div><b>${fmt(v)}</b></div>`).join("")}</div>
      ${notice(powerNote)}
      ${foot(tr("MDE is the approximate minimum detectable effect at the selected power. Power uses the assumed effect at the historical arm sizes. Two-sided α = 0.025 per contrast. No observed effects enter this calculation.","最小可检测效应按选定的目标功效估算。功效按原分组人数和假设增量计算，每项比较采用双侧 α = 0.025。未使用观察到的效应反推功效。"))}
    </section>`;
  }
  function design(){
    const a=D.audit;
    const tests=[
      [tr("Allocation ratio","分配比例"),"p = "+fmt(a.srm.p,4),tr("No imbalance flagged against 1:1:1 at α = 0.001.","按 1∶1∶1、α = 0.001 检查，未发现分配比例异常。")],
      [tr("Baseline balance","基线平衡"),fmt(a.baseline_max_abs_smd,4),tr("Largest absolute standardized mean difference.","各基线特征的最大绝对标准化均值差。")],
      [tr("Missing / invalid","缺失 / 异常"),`${a.missing_cells} / ${a.anomaly_flags}`,tr("The predefined field checks found no flags.","原计划的字段检查未发现异常。")],
      [tr("Identical rows","内容相同行"),fmt(a.identical_rows_all_members),tr(`${fmt(a.identical_row_patterns)} patterns. Equal rows may belong to different people. All were retained.`,`${fmt(a.identical_row_patterns)} 种相同模式。记录内容相同仍可能来自不同顾客，全部保留。`)],
      [tr("IDs and logs","身份与日志"),tr("Unavailable","不可用"),tr("No customer IDs or allocation and delivery logs. Repeated customers could make intervals too narrow.","无客户 ID、分配或送达日志。若存在重复客户，区间可能偏窄。")]
    ];
    return title(tr("Experiment design","实验设计"),tr("Three arms, one shared control","三个组别，共用一个对照组"),
      tr("Compare each merchandise email with no email. Measure a recorded purchase within two weeks of assignment.","分别比较男装邮件、女装邮件与不发邮件。主指标为分配后两周内有购买记录的比例。"))+
      allocation()+`<section class="card audit"><h2>${tr("Can we trust the assignment?","分组结果可靠吗？")}</h2>
        ${tests.map(([a,b,c],i)=>`<div class="test-row"><span class="test-label ${i>2?"amber":""}">${icon(i>2?"note":"check",17)}${a}</span><strong>${b}</strong><p>${c}</p></div>`).join("")}
        ${foot(tr("Balance checks alone cannot verify randomization. This retrospective analysis used a checksum-verified mirror. Outcome counts were visible during the audit, before effect estimation.","平衡检查无法独立证明随机化。本项目回顾性分析校验过哈希的镜像数据，效果估计前已在审计中看到结果计数。"))}</section>`+
      planning()+go("evidence",tr("Review the statistical evidence","查看统计证据"))+
      sources(srcStudy,srcAudit,srcPlan,srcPlanning,["history/audit/reports/scenario_power.csv","Power","功效"],["history/audit/reports/scenario_mde.csv","MDE","最小可检测效应"]);
  }
  const range = (r,fn) => `${fn(r.ci_low)} ${tr("to","至")} ${fn(r.ci_high)}`;
  function evidence(){
    const all=[...D.exploratory_visit,...D.exploratory_spend];
    const body=tr("Both tests compare one email with the same no-email group. To limit the family error rate to 5%, each two-sided test uses α = 0.025. The adjusted p-value is the smaller of twice the raw p-value and 1. Bonferroni allows a shared control.","两个检验共用不发邮件对照组。为将这组比较的第一类错误率控制在 5%，各双侧检验用 α = 0.025。校正 p 值为原始 p 值的两倍，最大取 1。Bonferroni 校正允许共用对照。");
    return title(tr("Statistical evidence","统计推断"),tr("How large is the purchase lift?","购买增量有多大？"),
      tr("The estimates compare purchase rates across everyone assigned. The intervals show how much uncertainty remains.","对比所有分配记录的购买率，结合区间判断增量的不确定性。"))+
      `<section class="card">${chartBase()}
        ${notice(tr(`The women’s email has a lower bound of ${fmt(to10k(D.primary[1].ci_low),1)} per 10,000. That leaves only ${fmt(to10k(D.primary[1].ci_low-D.benchmark),1)} above the fixed benchmark of 10. Neither comparison tests which campaign is better.`,
          `女装邮件每万次分配的新增购买者下限为 ${fmt(to10k(D.primary[1].ci_low),1)} 人，仅比 10 人的固定基准高 ${fmt(to10k(D.primary[1].ci_low-D.benchmark),1)} 人。两项检验均未直接比较邮件优劣。`))}
      </section>
      <section class="card">
        <div class="section-head"><h2>${tr("Two comparisons, one error budget","两次比较如何控制错误率？")}</h2><span class="tag">${tr("Primary · 5% family error rate","主分析 · 族错误率 5%")}</span></div>
        <p class="intro">${tr("The adjusted p-values test zero difference. The 10-per-10,000 scenario is assessed by comparing interval bounds only.","校正 p 值检验的是购买率差为零。每万人新增 10 人的情景只与区间端点比较。")}</p>
        <div class="stat-table" role="table" aria-label="${tr("Primary comparisons","总体主比较")}">
          <div class="stat-row heading" role="row">${[tr("vs. no email","相对不发邮件"),tr("Effect · pp","增量 · 百分点"),tr("97.5% interval · pp","97.5% 区间 · 百分点"),tr("Raw p","原始 p"),tr("Adjusted p","校正 p")].map(n=>`<span role="columnheader">${n}</span>`).join("")}</div>
          ${D.primary.map((r,i)=>`<div class="stat-row" role="row"><strong role="rowheader">${arm(i)}</strong>
            ${[[tr("Effect · pp","增量 · 百分点"),sign(r.difference*100,4)],[tr("97.5% interval · pp","97.5% 区间 · 百分点"),range(r,v=>sign(v*100,4))],[tr("Raw p","原始 p"),prob(r.p_raw)],[tr("Adjusted p","校正 p"),prob(r.p_bonferroni)]].map(([k,v])=>`<span role="cell" data-col="${k}">${v}</span>`).join("")}</div>`).join("")}
        </div>
        ${foot(tr("Both adjusted intervals exclude zero. Each email has evidence of a positive difference under the study assumptions. pp means percentage points.","两组校正后的区间均不包含零。在原分析假设下，两种邮件都有正向增量证据。"))}
        ${details(tr("Why 97.5% for each interval?","为什么每个区间用 97.5%？"),`<p>${body}</p>`)}
        ${details(tr("How the intervals were validated","区间如何计算和验证"),`<p>${tr("The absolute effect is the assigned email rate minus the no-email rate. Miettinen–Nurminen score inference constrains that difference, estimates the two probabilities under each proposed value and applies the N/(N−1) correction. Inverting the score tests gives the approximate interval endpoints.","绝对效应等于邮件组购买率减去对照组购买率。Miettinen–Nurminen 修正得分法在给定差值下估计两个受约束的概率，并使用 N/(N−1) 方差修正。通过数值反演检验得到近似区间端点。")}</p>
          <p>${tr("Synthetic checks before the effect run exposed a discrepancy in a library calculation at nonzero null values. The analysis retained the direct likelihood solver and checked endpoints independently with corrected polynomial equations. The original failed checks are documented.","效果计算前的合成测试发现，统计库在非零原假设下给出的结果存在差异。项目保留直接似然求解，并用校正后的独立多项式方程验证端点，原始失败记录也已留存。")}</p>${out(srcMethod[0],tr("Read the validation record","查看验证记录"))}`)}
      </section>
      <section class="card">
        <div class="section-head"><h2>${tr("Visits and spending","访问与消费")}</h2>${brow(tr("Exploratory","探索性"),"hypo")}</div>
        <p class="intro">${tr("Differences versus no email, with nominal 95% intervals. Spending includes all zero values and describes revenue, not margin.","下表以不发邮件为对照，列出名义 95% 区间。人均消费额保留零值，不能据此确定贡献利润。")}</p>
        <div class="secondary">${all.map((r,k)=>{
          const show=k<2?v=>sign(v*100,3):v=>"+$"+fmt(v,4);
          return `<div><span>${arm(k%2)} · ${k<2?tr("Visit rate (pp)","访问率（百分点）"):tr("Spend per assignment","每次分配的消费额")}</span><strong>${show(r.difference)}</strong><span>${range(r,show)}</span></div>`;
        }).join("")}</div>
        ${foot(tr("Spending uses 20,000 within-arm bootstrap draws with a shared control, seed 20261017 and percentile intervals. Secondary comparisons have no multiplicity adjustment.","消费额分析在组内进行 20,000 次自助抽样，共用对照组抽样，种子为 20261017，取百分位区间。次要指标未做多重比较校正。"))}
      </section>`+go("decision",tr("Test a business threshold","调整业务门槛"))+sources(srcPrimary,srcCode,srcMethod,["reports/exploratory_visit.csv","Visits","访问"],["reports/exploratory_spend.csv","Spend","消费"]);
  }

  const statusText = key=>({
    above:tr("Above threshold","高于门槛"),
    cross:tr("Threshold in range","区间包含门槛"),
    below:tr("Below threshold","低于门槛")
  }[key]);
  const moneyText = key=>({
    above:tr("Positive throughout","上下限均为正"),
    cross:tr("Includes break-even","区间包含盈亏平衡点"),
    below:tr("Negative throughout","上下限均为负")
  }[key]);
  function thresholdResults(){
    const t=state.threshold;
    const keys=D.primary.map(r=>M.status(to10k(r.ci_low),to10k(r.ci_high),t));
    const shown=keys.map((k,i)=>`<div class="judgment"><span>${arm(i)}</span><b class="badge ${k}">${statusText(k)}</b></div>`).join("");
    const count=keys.filter(k=>k==="above").length;
    const summary=[
      tr("Neither lower bound clears this threshold. Review the uncertainty before making a commitment.","两组下限都未超过当前门槛。决定是否投放前，还需评估不确定性。"),
      tr("Only the men’s email clears this threshold across its entire interval. This does not establish campaign superiority.","仅男装邮件的整个区间超过这一门槛。由此无法判定两种邮件孰优。"),
      tr("Both lower bounds clear this threshold. Check actual costs and margin before scaling.","两组区间的下限均超过当前门槛。扩大投放前应核实成本和贡献利润。")
    ][count];
    return `<div class="judgments" role="status">${shown}</div>${forest(D.primary,{threshold:t,compact:true})}
      ${notice(summary)}`;
  }
  function thresholdSection(){
    return `<section class="card threshold-card">
      <div class="section-head"><h2>${tr("How much lift would you need?","至少要增加多少购买者？")}</h2>${brow(tr("Scenario","情景假设"),"hypo")}</div>
      <p class="intro">${tr("Choose a minimum lift per 10,000 assignments. Only the amber line moves. The original 97.5% intervals and tests stay fixed.","设置每万次分配的最低增量。图中只移动琥珀色门槛线，原始校正区间和检验结果保持不变。")}</p>
      <div class="decision-grid">
        <div class="control-box">
          <label for="threshold">${tr("Minimum additional purchasers","最低新增购买人数")}</label>
          <output for="threshold" id="goal"></output>
          <input id="threshold" type="range" min="0" max="100" step="1" value="${state.threshold}" aria-describedby="threshold-reference">
          <div class="ends"><span>0</span><span>100</span></div>
          <div class="presets">${[10,20,60].map(t=>button("threshold",t,t===10?tr("10 · Study","10 · 原基准"):String(t),state.threshold===t)).join("")}</div>
          <p id="threshold-reference">${tr("Study benchmark ≡ 10 per 10,000 (+0.10 pp). Other values are what-if scenarios.","原始基准为每万人 10 人（+0.10 个百分点）。其他取值仅用于情景分析。")}</p>
        </div>
        <div class="threshold-output" id="threshold-chart">${thresholdResults()}</div>
      </div>
      ${foot(tr("A threshold inside an interval leaves the business question unresolved. The p-values test a difference of zero only. Economics below use a separate break-even threshold.","若门槛落在区间内，现有证据无法确定是否达到该门槛。p 值只检验零差异。下方模拟另用成本和贡献利润推算盈亏平衡线。"))}
    </section>`;
  }
  const inputSpec = () => [
    ["n",tr("Assignments per campaign","单个方案分配次数"),tr("Whole number · 1 to 10,000,000","整数 · 1 至 10,000,000"),1,10000000,0],
    ["cost",tr("Cost per assignment","每次分配成本"),tr("$0 to $100 · Up to 4 decimals","0 到 100 美元 · 最多四位小数"),0,100,4],
    ["margin",tr("Contribution per extra buyer","每位新增购买者的贡献利润"),tr("$0.01 to $10,000 · Up to 2 decimals","0.01 到 10,000 美元 · 最多两位小数"),0.01,10000,2]
  ];
  const parsed = (s,min,max,digits)=>{
    const num=Number(s);
    const ok=digits?new RegExp(`^(?:[0-9]+(?:\\.[0-9]{1,${digits}})?|\\.[0-9]{1,${digits}})$`):/^[0-9]+$/;
    return ok.test(s) && Number.isFinite(num) && num>=min && num<=max?num:null;
  };
  function simulated(){
    const fields=inputSpec();
    const v=fields.map(([id,,,min,max,digits])=>{
      const form=$("input-"+id);
      const raw=state.inputs[id].trim();
      const value=parsed(raw,min,max,digits);
      form.setAttribute("aria-invalid",String(value===null));
      return value;
    });
    const failure=v.indexOf(null);
    if(failure!==-1){
      const [,name,hint]=fields[failure];
      return `<div class="error" role="alert">${icon("note")}<span><b>${name}</b> · ${hint}. ${tr("Enter a valid value to calculate both scenarios.","请输入有效数值后再比较两个方案。")}</span></div>`;
    }
    const sims=D.primary.map(r=>M.economics(r,...v));
    const breakeven=sims[0].breakeven;
    const floor=breakeven>0&&breakeven<0.005?"&lt; 0.005":fmt(breakeven,2);
    const downside=sims.flatMap((s,i)=>s.net>0&&s.low<0?[arm(i)]:[]);
    const lesson=downside.length?tr(
      `${downside.join(" and ")} ${downside.length===1?"has":"have"} a positive modeled contribution at the point estimate and a loss at the lower bound. Verify costs and margins in a holdout test.`,
      `${downside.join("和")}的点估计对应正净贡献，但按效应下限计算会亏损。建议保留对照组验证真实成本和贡献利润。`
    ):sims.every(s=>s.verdict==="above")?tr(
      "Both lower-bound scenarios cover contact costs. Verify the assumed margin and check unsubscribe costs in a new holdout test.",
      "两组下限情景均能覆盖触达成本。建议在有对照的新实验中核实贡献利润与退订成本。"
    ):sims.every(s=>s.verdict==="below")?tr(
      "Even the upper-bound scenarios fall short. Revisit the cost assumptions before proposing a larger send.",
      "即使按两组效应上限推算也无法回本。建议先检查成本假设，再考虑扩大投放。"
    ):tr("At least one scenario may fail to cover costs. Keep the no-email holdout and verify net contribution.","至少一个方案可能无法覆盖成本。保留不发邮件对照组，验证真实净贡献。");
    return `<div class="break-line"><span>${tr("Break-even lift","盈亏平衡所需增量")}</span><strong>${floor} <small>${tr("per 10,000","人 / 万次")}</small></strong></div>
      ${breakeven>10000?notice(tr("The break-even lift exceeds 100 percentage points. Check your cost and contribution assumptions.","盈亏平衡所需提升超过 100 个百分点。请检查假设的单位成本和贡献利润。"),"warn"):""}
      <div class="profit-cards">${sims.map((s,i)=>`<section class="profit series-${i}">
        <div class="profit-head">${icon("mail",17)}${arm(i)}</div>
        <span>${tr("Modeled net contribution","情景净贡献")}</span>
        <strong class="profit-num">${usd(s.net)}</strong>
        <span class="badge ${s.verdict}">${moneyText(s.verdict)}</span>
        <dl>${[
          [tr("Expected extra buyers","预计新增购买者"),M.expectedBuyers(s.purchasers)],
          [tr("Contribution","新增贡献"),usd(s.gross)],
          [tr("Contact cost","触达费用"),usd(s.expense)],
          [tr("At lower bound","按效应下限"),usd(s.low)],
          [tr("At upper bound","按效应上限"),usd(s.high)]
        ].map(([k,t])=>`<div><dt>${k}</dt><dd>${t}</dd></div>`).join("")}</dl>
      </section>`).join("")}</div>
      ${notice(lesson)}
      ${foot(tr("Each card models a separate send. Extra buyers are expectations and can be fractional. Only the historical lift varies across bounds. Calculations use unrounded estimates.","两个方案按相同投放规模分别模拟，不可加总。预计新增购买人数是期望值，可以有小数。上下限仅改变历史购买率增量，计算使用未四舍五入的估计值。"))}`;
  }
  function finance(){
    return `<section class="card finance" id="economics">
      <div class="section-head"><h2>${tr("Would the campaign cover its cost?","新增购买能覆盖投放成本吗？")}</h2>${brow(tr("Hypothetical · USD","假设推算 · 美元"),"hypo")}</div>
      <div class="hypo-note">${icon("note",20)}<p><strong>${tr("These are hypothetical inputs.","以下参数完全是假设。")}</strong> ${tr("The historical experiment recorded neither contact costs nor margins. Only the purchase lift and interval endpoints come from the study.","历史实验没有记录触达成本或贡献利润。这里只有购买率增量和区间端点来自原实验。")}</p></div>
      <div class="decision-grid model">
        <div class="inputs">
          <h3>${icon("sliders",18)}${tr("Your assumptions","你的假设参数")}</h3>
          ${inputSpec().map(([id,name,hint])=>`<label for="input-${id}">${name}</label>
            <div class="field">${id!=="n"?'<span>$</span>':""}<input id="input-${id}" type="text" inputmode="${id==="n"?"numeric":"decimal"}" autocomplete="off" spellcheck="false" aria-describedby="${id}-hint" value="${safe(state.inputs[id])}"></div>
            <small id="${id}-hint">${hint}</small>`).join("")}
          <button type="button" class="undo" data-action="defaults">${icon("reset",15)}${tr("Restore example inputs","恢复示例参数")}</button>
        </div>
        <div id="calculated" aria-live="polite" aria-atomic="true"></div>
      </div>
      ${details(tr("How the scenario is calculated","展开计算与限制"),`<p class="formula">${tr("Net contribution = assignments × (purchase rate difference × contribution per extra buyer − contact cost)","净贡献 = 分配次数 ×（购买率差 × 每位新增购买者的贡献利润 − 每次分配成本）")}</p>
      <p>${tr("For break-even buyers per 10,000, divide cost by contribution and multiply by 10,000. The lower and upper scenarios substitute the corresponding historical effect bounds, holding all inputs constant.","每万人盈亏平衡点等于每次分配成本除以每位新增购买者贡献利润，再乘以 10,000。上下限情景只代入历史效应的区间端点，其余输入固定。")}</p>
      <p>${tr("This assumes the historical lift transfers and each extra buyer makes the same contribution. The range omits uncertainty in costs, margin and future audience behavior. Discounts, campaign overhead and unsubscribes can change the result. No observed profit or ROI is available.","模型假设历史效应可以外推，且每位新增购买者的贡献相同。情景范围没有计入成本、利润率与未来人群行为的不确定性。折扣、固定费用和退订也会影响结果。原实验没有实际净利润或投资回报率数据。")}</p>`)}
    </section>`;
  }
  function nextStudy(){
    const steps=[
      [tr("Define the decision","明确决策依据"),tr("Use verified costs and margins to set the minimum worthwhile 14-day purchase lift. Agree on a minimum net contribution per assignment and a maximum increase in unsubscribes.","根据核实过的成本和贡献利润设定 14 天购买率的最低增量。提前约定每次分配的最低净贡献和可接受的退订率增幅上限。")],
      [tr("Randomize once per customer","按客户独立随机分配"),tr("Use a stable customer ID. Block by urbanicity, then assign 1:1:1 to the two emails or a no-email holdout. Log assignment, delivery and overlapping campaigns.","按稳定客户 ID 去重，在每个城乡类型内按 1∶1∶1 分到两种邮件和不发邮件对照组。保存分配、送达与同期活动日志。")],
      [tr("Fix the sample and the clock","预先确定样本与停止规则"),tr("Power both comparisons against the business hurdle using a current baseline and a plausible effect above that hurdle. Fix the error budget, sample size and stopping rule before launch. Wait 14 days after the last assignment before reading outcomes.","用新的基线和合理预期的增量，按超出业务门槛的幅度为两项比较规划功效。预先确定多重比较方案、样本量和停止规则，达到计划人数即停止纳入，最后一次分配满 14 天后统一分析。")],
      [tr("Decide with guardrails","结合风险指标决策"),tr("Analyze all customers as assigned. For each campaign, require the adjusted lower bound to exceed the purchase hurdle. Check incremental net contribution and unsubscribe limits before expanding. Keep the holdout if evidence remains inconclusive.","按原分配分析所有客户。每个方案都要看购买增量校正区间下限是否超过门槛，再核对增量净贡献与退订上限。只有全部达标才考虑扩大投放，证据不足时保留对照。")],
      [tr("Check regional variation separately","单独检验地区差异"),tr("If targeting matters, power a prespecified treatment-by-region interaction and control multiplicity. Test a direct campaign contrast separately before choosing a winner.","若需按地区投放，应预设邮件与地区的交互检验，单独规划样本量并处理多重比较。若需选出更优邮件，应事先设计两组直接比较。")]
    ];
    return `<section class="card next" id="next-test">
      <div class="section-head"><h2>${tr("What would we test next?","下一轮怎么验证？")}</h2>${brow(tr("Proposed design","设计建议"),"proposed")}</div>
      <p class="intro">${tr("A new, cost-aware experiment would answer the rollout question. This plan has not been run.","建议开展一轮记录真实成本的实验来决定是否扩大投放。以下方案尚未执行。")}</p>
      <ol>${steps.map(([h,p])=>`<li><div><h3>${h}</h3><p>${p}</p></div></li>`).join("")}</ol>
      ${details(tr("What additional data would we need?","还需要采集哪些数据？"),`<p>${tr("Record order contribution after discounts, returns and variable costs, plus actual campaign costs and unsubscribes. Include non-buyers. Subtract the control mean from each campaign’s mean net contribution per assigned customer. Prespecify the return window and how uncertainty in contribution and unsubscribe differences affects rollout.","记录扣除折扣、退货和变动成本后的订单贡献，另记实际营销成本与退订。保留未购买客户，用各邮件组每位分配客户的平均净贡献减去对照组均值。预先规定退货观察期，以及净贡献和退订率差异的不确定性如何影响决策。")}</p>`)}
      ${foot(tr("The planning examples on the Design page address a difference from zero. A positive rollout threshold or a separate unsubscribe limit requires its own sample-size calculation.","实验设计页的历史审计表按检出相对零的差异规划。若要求超过正的业务门槛，或对退订率设定独立的风险标准，需另算样本量。"))}
      ${link("design",tr("Explore planning assumptions","查看样本量情景"),"text-link","planning")}
      </section>`;
  }
  function decision(){
    return title(tr("Decision lab","业务决策"),tr("Should we send more emails?","该扩大邮件投放吗？"),
      tr("First set a minimum purchase lift. Then model the cost of reaching customers. The experiment measured purchases, not profitability.","先判断购买增量是否达标，再用假设成本模拟净贡献。历史数据没有记录盈利情况。"))+
      `<div class="jump">${link("decision",tr("Cost simulator","成本模拟"),"text-link","economics")}${link("decision",tr("Next experiment","下一轮实验"),"text-link","next-test")}</div>`+
      thresholdSection()+finance()+nextStudy()+sources(srcPrimary,srcStudy,srcPlan);
  }

  function regions(){
    const cities=["Urban","Suburban","Rural"];
    const rows=D.exploratory_regions.filter(r=>r.region===state.region);
    const control=rows[0];
    const rural=D.exploratory_regions.find(r=>r.region==="Rural"&&r.treatment===D.primary[1].treatment);
    return title(tr("Regional exploration","地区探索"),tr("Do we have enough evidence to target by region?","足以支持分地区投放吗？"),
      tr("No. All six estimates are exploratory. The study did not test regional interactions or adjust these intervals for multiple comparisons.","目前证据不足。六项比较均为探索性分析，未检验交互效应，也未做多重比较校正。"),"hypo")+
      `<section class="card regions"><div class="chart-top"><div><h2>${tr("Purchase rate differences","购买率差异")}</h2>
        <p>${tr("Percentage points vs. no email · Same scale for all regions","相对不发邮件的百分点差 · 各地区共用同一坐标轴")}</p></div>
        ${brow(tr("Exploratory · 95%","探索性 · 95%"),"hypo")}</div>
        <div class="region-grid">
          ${forest(D.exploratory_regions,{regional:true,unit:"pp"})}
          <section class="regional-detail">
            <h3>${tr("Inspect the denominators","查看各组分母")}</h3>
            ${segments("regionpick",cities.map(c=>[c,group(c)]),state.region,tr("Show regional counts","切换地区计数"))}
            <div aria-live="polite">
              <h3>${group(state.region)} · ${tr("Purchases / assigned","购买人数 / 分配人数")}</h3>
              ${[...rows,control].map((r,i)=>{
                const k=i===2?"control":"treatment",n=r["n_"+k],count=r["events_"+k];
                return `<div class="reg-arm series-${i}"><span>${arm(i)}</span><strong>${fmt(count)} / ${fmt(n)}</strong><small>${pct(count/n)}</small></div>`;
              }).join("")}
              ${foot(tr("Each email is compared with the same local control.","两个邮件组均与该地区同一对照组比较。"))}
            </div>
            ${notice(rows.some(r=>r.ci_low<=0&&r.ci_high>=0)?tr("The women’s interval crosses zero. A decrease and an increase are both compatible with these data.","女装邮件的区间跨零。现有数据同时容许购买率上升或下降。"):
              tr("Both intervals are positive here. That does not establish that the effects differ across regions.","该地区两个区间均在零以上，仍无法据此断言地区间效应不同。"))}
          </section>
        </div>
        ${foot(tr("Select a region to inspect counts. All six intervals stay visible. The labels describe urbanicity, not city-level preferences.","选择地区查看计数，六个区间始终保留。分组描述城乡类型，无法识别具体城市的消费偏好。"))}</section>
      <section class="card"><h2>${tr("What would change the recommendation?","什么证据会改变投放建议？")}</h2>
      <p class="intro">${tr(`The rural women’s email estimate is ${rateDelta(rural.difference)}. Its interval runs from ${range(rural,rateDelta)}. A positive result in another region cannot establish a difference between regions.`,
        `农村女装邮件的增量估计为 ${rateDelta(rural.difference)}，区间为 ${range(rural,rateDelta)}。其他地区的结果为正，仍不能证明地区之间存在差异。`)}</p>
      ${link("decision",tr("See a proposed interaction test","查看下一轮交互检验建议"),"text-link","next-test")}</section>`+
      sources(srcRegions,srcStudy,srcAudit);
  }
  const pageViews={overview,design,evidence,decision,regions};
  function route(page=state.page,focus=""){
    const opts=new URLSearchParams();
    if(state.zh) opts.set("zh","true");
    if(page==="regions"&&state.region!=="Rural") opts.set("region",state.region);
    if(page==="decision"&&state.threshold!==10) opts.set("threshold",String(state.threshold));
    if((page==="overview"||page==="evidence")&&state.unit!=="ten") opts.set("unit",state.unit);
    if(page==="design"){
      if(state.arm) opts.set("arm",String(state.arm));
      for(const [k,d] of [["base",0.01],["delta",0.001],["power",0.8]]){
        if(state[k]!==d) opts.set(k,String(state[k]));
      }
    }
    if(focus) opts.set("view",focus);
    return "#"+page+(opts.size?"?"+opts:"");
  }
  function readRoute(){
    const [page,search]=location.hash.slice(1).split("?");
    const opts=new URLSearchParams(search||"");
    state.page=pages.includes(page)?page:"overview";
    state.zh=opts.get("zh")==="true";
    const number=(name,choices,fallback)=>choices.includes(Number(opts.get(name)))?Number(opts.get(name)):fallback;
    state.focus=({decision:["economics","next-test"],design:["planning"]}[state.page]||[]).includes(opts.get("view"))?opts.get("view"):"";
    if(state.page==="overview"||state.page==="evidence") state.unit=opts.get("unit")==="pp"?"pp":"ten";
    if(state.page==="design"){
      state.base=number("base",[.005,.01,.02],.01);
      state.delta=number("delta",[.001,.002,.003],.001);
      state.power=number("power",[.8,.9],.8);
      state.arm=number("arm",[0,1,2],0);
    }
    if(state.page==="decision"){
      const t=opts.get("threshold");
      state.threshold=t!==null&&/^\d{1,3}$/.test(t)&&Number(t)<=100?Number(t):10;
    }
    if(state.page==="regions") state.region=["Urban","Suburban","Rural"].includes(opts.get("region"))?opts.get("region"):"Rural";
  }
  function track(){
    // Cost inputs stay in memory and never enter a URL, cookies or storage.
    try{ history.replaceState(null,"",route(state.page,state.focus)); }catch{ /* Some offline viewers disallow history changes. */ }
    document.querySelectorAll("[data-route]").forEach(a=>{
      const [p,q]=a.getAttribute("href").slice(1).split("?");
      a.setAttribute("href",route(p,new URLSearchParams(q||"").get("view")||""));
    });
  }
  function updateGoal(force){
    const t=state.threshold;
    const hint=`${t} ${tr("per 10,000","人 / 万次")} · ${fmt(t/100,2)} ${pp()}`;
    $("goal").innerHTML=`<strong>${t}</strong><span>${tr("per 10,000","人 / 万次")}<br>${fmt(t/100,2)} ${pp()}</span>`;
    $("threshold").value=t;
    $("threshold").setAttribute("aria-valuetext",hint);
    $("threshold").style.setProperty("--fill",`${t}%`);
    if(force) $("threshold-chart").innerHTML=thresholdResults();
    document.querySelectorAll("[data-threshold]").forEach(el=>el.setAttribute("aria-pressed",String(t===Number(el.dataset.threshold))));
  }
  function show({jump=false,refocus="",keepOpen=[]}={}){
    document.documentElement.lang=tr("en","zh-CN");
    document.title="Hillstrom · "+tr(names,namesZh)[pages.indexOf(state.page)]+tr(" | Email experiment"," | 邮件增量实验");
    $("skip").textContent=tr("Skip to findings","跳到正文");
    $("header").innerHTML=masthead();
    $("main").innerHTML=`<div class="wrap">${pageViews[state.page]()}</div>`;
    $("footer").innerHTML=`<div class="wrap"><span>Hillstrom <b>·</b> ${tr("Historical experiment analysis","历史邮件实验分析")}</span><span>${tr("Two-week outcome · All assigned rows retained","两周购买指标 · 保留所有分配记录")}</span></div>`;
    if(state.page==="decision"){
      updateGoal(false);
      $("calculated").innerHTML=simulated();
    }
    document.querySelectorAll("details").forEach((d,i)=>{d.open=keepOpen.includes(i);});
    if(refocus) document.querySelector(refocus)?.focus({preventScroll:true});
    if(jump){
      const node=$(state.focus)||$("main");
      node.setAttribute("tabindex","-1");
      node.focus({preventScroll:true});
      if(state.focus) node.scrollIntoView({block:"start"});
      else window.scrollTo(0,0);
    }
  }
  function navigate(){
    if(location.hash==="#main"){ $("main").focus(); return; }
    readRoute();show({jump:true});
  }
  $("skip").addEventListener("click",event=>{
    event.preventDefault();$("main").focus();$("main").scrollIntoView({block:"start"});
  });
  document.addEventListener("click",event=>{
    const a=event.target.closest("a[data-route]");
    if(a && a.hash===location.hash && !event.ctrlKey&&!event.shiftKey&&!event.metaKey&&!event.altKey){
      event.preventDefault();navigate();return;
    }
    const btn=event.target.closest("button");
    if(!btn)return;
    const [k,val]=Object.entries(btn.dataset)[0]||[];
    const keepOpen=[...document.querySelectorAll("details")].flatMap((d,i)=>d.open?[i]:[]);
    if(k==="action"&&val==="defaults"){
      state.inputs={...defaults};
      for(const [id,value] of Object.entries(defaults)) $("input-"+id).value=value;
      $("calculated").innerHTML=simulated();
      return;
    }
    if(k==="threshold"){
      state.threshold=Number(val);updateGoal(true);track();return;
    }
    if(k==="action"&&val==="lang") state.zh=!state.zh;
    else if(k==="region"||k==="regionpick") state.region=val;
    else if(k==="unit") state.unit=val;
    else if(["base","delta","power","arm"].includes(k)) state[k]=Number(val);
    else return;
    track();
    show({refocus:`[data-${k}="${val}"]`,keepOpen});
  });
  document.addEventListener("input",event=>{
    const el=event.target;
    if(el.id==="threshold"){
      state.threshold=Number(el.value);updateGoal(true);track();
    } else if(el.id.startsWith("input-")){
      const key=el.id.substring(6);
      if(!Object.hasOwn(defaults,key))return;
      state.inputs[key]=el.value;
      $("calculated").innerHTML=simulated();
    }
  });
  if(!D||!M){
    $("main").innerHTML='<p class="wrap">Keep all five preview files together. 请保留全部五个预览文件。</p>';
    return;
  }
  window.addEventListener("hashchange",navigate);
  readRoute();show({jump:Boolean(state.focus)});
})();
