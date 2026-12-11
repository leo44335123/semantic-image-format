/* viewer-qa 独立验收 harness —— 不 import / 复用实现者任何自测脚本。
   注入到 viewer 副本，在 DOMContentLoaded（init 之后）执行，把结构化结果写入 #qaOutput。*/
(function(){
  var QA = window.QA = window.QA || {};
  function push(name, pass, actual, expected, evidence){
    QA.results.push({name:name, pass:!!pass, actual:actual, expected:expected, evidence:evidence||""});
  }
  function txt(id){ var e=document.getElementById(id); return e ? e.innerHTML : ""; }
  function has(h, s){ return String(h).indexOf(s) >= 0; }
  function jsonPathCompare(a, b){ return JSON.stringify(a)===JSON.stringify(b); }

  QA.results = [];
  QA.done = false;

  // 把内部函数结果暴露出来（都是 viewer 里的顶层函数 / var）
  QA.fn = {
    checkObjectPartsJS: typeof checkObjectPartsJS==="function" ? checkObjectPartsJS : null,
    canonicalObjectCategoryJS: typeof canonicalObjectCategoryJS==="function" ? canonicalObjectCategoryJS : null,
    partsForCategoryJS: typeof partsForCategoryJS==="function" ? partsForCategoryJS : null,
    renderPartsCheck: typeof renderPartsCheck==="function" ? renderPartsCheck : null,
    renderSyncCheck: typeof renderSyncCheck==="function" ? renderSyncCheck : null,
    buildSvg: typeof buildSvg==="function" ? buildSvg : null,
    svgArrayOfStringsJS: typeof svgArrayOfStringsJS==="function" ? svgArrayOfStringsJS : null,
    svgXmlEscapeJS: typeof svgXmlEscapeJS==="function" ? svgXmlEscapeJS : null,
    svgCanonNumJS: typeof svgCanonNumJS==="function" ? svgCanonNumJS : null,
    compactJsonText: typeof compactJsonText==="function" ? compactJsonText : null,
    rawSemanticJsonText: typeof rawSemanticJsonText==="function" ? rawSemanticJsonText : null,
    sha256Hex: typeof sha256Hex==="function" ? sha256Hex : null
  };

  function run(){
    var errs = [];
    function guard(label, fn){
      try { return fn(); }
      catch(e){ errs.push(label+": "+(e && e.message ? e.message : String(e))); return null; }
    }

    /* ---------- V2: 内置 AI 完整语义样例：真实点击 demoFullBtn ---------- */
    guard("click demoFullBtn", function(){ document.getElementById("demoFullBtn").click(); });
    var sem = (typeof currentSemantic!=="undefined") ? currentSemantic : null;
    var aiHtml = txt("secAI"), partsHtml = txt("secParts"), syncHtml = txt("secSync");
    push("V2.NoThrow_ai_full", errs.length===0, errs.join(" | "), "无异常", "errs="+errs.length);
    push("V2.semanticLoaded", !!sem && sem.caption && sem.caption.short==="街景行人与车辆",
         sem && sem.caption ? sem.caption.short : String(sem), "街景行人与车辆", "currentSemantic.caption.short");

    push("V2.sourceNotice", has(aiHtml,"ai-source-notice") && has(aiHtml,"objects/bbox 由生图模型自报估计") && has(aiHtml,"不得作识别证据"),
         "notice存在="+has(aiHtml,"ai-source-notice")+" text="+has(aiHtml,"不得作识别证据"), "醒目来源声明含不得作识别证据", "secAI.innerHTML 片段");
    push("V2.dataStatusBadge", has(aiHtml,"badge-warn") && has(aiHtml,"data_status: example"),
         "badge-warn="+has(aiHtml,"badge-warn")+" example="+has(aiHtml,"data_status: example"), "example→badge-warn", "secAI.innerHTML");
    push("V2.exampleNoticeBanner", has(aiHtml,"example-banner") && has(aiHtml,"示例/虚构"),
         "banner="+has(aiHtml,"example-banner"), "example_notice 横幅", "secAI.innerHTML");

    /* ---------- V2: parts 汇总数值 ---------- */
    var rep = QA.fn.checkObjectPartsJS ? guard("checkObjectPartsJS", function(){ return QA.fn.checkObjectPartsJS(sem); }) : null;
    push("V2.parts.summary", !!rep && rep.checked===3 && rep.objects_with_gaps===1 && rep.status==="needs_attention" && rep.dict_version==="1.0.0",
         rep ? JSON.stringify({dict_version:rep.dict_version,checked:rep.checked,gaps:rep.objects_with_gaps,unknown:rep.unknown_categories,status:rep.status}) : "null",
         "checked=3,gaps=1,status=needs_attention,dict_version=1.0.0", "checkObjectPartsJS(ai_full)");
    var f1 = rep && rep.items ? rep.items.filter(function(it){return it.object_id==="f1";})[0] : null;
    push("V2.parts.f1_gaps", !!f1 && f1.category==="face" && has(f1.missing_required.join(","),"ears") && has(f1.missing_required.join(","),"hairstyle") && f1.status==="needs_attention",
         f1 ? JSON.stringify(f1) : "null", "f1 缺 ears/hairstyle 且 needs_attention", "items[f1]");
    push("V2.parts.o1_ok", !!rep && rep.items.some(function(it){return it.object_id==="o1" && it.status==="ok" && it.dict_hit===true;}),
         rep ? JSON.stringify(rep.items.filter(function(it){return it.object_id==="o1";})) : "null", "o1 person 部件齐全 ok", "items[o1]");
    push("V2.parts.renderedTable", has(partsHtml,"objects_with_gaps") && has(partsHtml,"f1") && has(partsHtml,"needs_attention"),
         "table="+has(partsHtml,"f1"), "逐对象表含 f1 与汇总", "secParts.innerHTML");

    /* ---------- V2: 9 类字典 / background 字段 / 别名 / 未知类别 / 软降级 ---------- */
    push("V2.dict.nineCategories", (typeof OBJECT_PART_DICT_JS!=="undefined") && OBJECT_PART_DICT_JS.length===9,
         (typeof OBJECT_PART_DICT_JS!=="undefined")?OBJECT_PART_DICT_JS.length:"undef", "9", "OBJECT_PART_DICT_JS.length");
    var bg = (typeof partsForCategoryJS!=="undefined" && QA.fn.partsForCategoryJS) ? QA.fn.partsForCategoryJS("background") : null;
    push("V2.dict.backgroundFields", !!bg && ["scene_type","background_elements","lighting","color_tone"].every(function(x){return bg.required.indexOf(x)>=0;}) &&
         ["weather","time_of_day","depth"].every(function(x){return bg.optional.indexOf(x)>=0;}),
         bg?JSON.stringify(bg):"null", "必需4/可选3", "partsForCategoryJS('background')");
    var aliases = ["scene","scenery","environment","backdrop","setting"];
    var aliasRes = QA.fn.canonicalObjectCategoryJS ? aliases.map(function(a){return a+"="+QA.fn.canonicalObjectCategoryJS(a);}).join(",") : "null";
    push("V2.dict.aliases", !!QA.fn.canonicalObjectCategoryJS && aliases.every(function(a){return QA.fn.canonicalObjectCategoryJS(a)==="background";}),
         aliasRes, "5 别名→background", "canonicalObjectCategoryJS");
    var prefixHit = QA.fn.canonicalObjectCategoryJS ? QA.fn.canonicalObjectCategoryJS("scene_outdoor_city") : null;
    push("V2.dict.prefixHit", prefixHit==="background", String(prefixHit), "background", "canonicalObjectCategoryJS('scene_outdoor_city')");
    var unknownCat = QA.fn.partsForCategoryJS ? QA.fn.partsForCategoryJS("ufo_alien_x") : "n/a";
    push("V2.dict.unknownCategory", unknownCat===null, String(unknownCat), "null(软降级)", "partsForCategoryJS('ufo_alien_x')");
    // 未知类别对象：status=unknown_category 且 missing_required 为空
    var fakeUnknown = {caption:{short:"x",confidence:1},objects:[{id:"u1",category:"ufo_alien_x",confidence:0.5,bbox_2d:{coords_norm:[0,0,0.1,0.1]},attributes:["warp"]}]};
    var repU = QA.fn.checkObjectPartsJS ? QA.fn.checkObjectPartsJS(fakeUnknown) : null;
    var u1 = repU && repU.items ? repU.items[0] : null;
    push("V2.parts.unknownStatus", !!u1 && u1.status==="unknown_category" && u1.missing_required.length===0 && u1.dict_hit===false,
         u1?JSON.stringify(u1):"null", "unknown_category 且 missing_required=[]", "checkObjectPartsJS(ufo)");
    // 取不到 x_object_parts：按 attributes 软降级，不抛错不伪造
    var degradeSem = JSON.parse(JSON.stringify(sem)); delete degradeSem.extensions.x_object_parts;
    var degHtml = QA.fn.renderPartsCheck ? guard("renderPartsCheck-degrade", function(){ return QA.fn.renderPartsCheck(degradeSem); }) : null;
    push("V2.parts.attributesFallback", !!degHtml && has(degHtml,"软降级") && has(degHtml,"attributes") && !has(degHtml,"undefined"),
         degHtml?degHtml.slice(0,220):"null", "无 x_object_parts 时按 attributes 软降级", "renderPartsCheck(去掉x_object_parts)");

    /* ---------- V3: 同步检查 ---------- */
    push("V3.ai_full_consistent", has(syncHtml,"sync-ok") && has(syncHtml,"一致：字节 SHA-256 与尺寸均匹配"),
         "sync-ok="+has(syncHtml,"sync-ok")+" verdict="+has(syncHtml,"一致：字节 SHA-256 与尺寸均匹配"), "ai_full 应为一致(绿)", "secSync.innerHTML");
    push("V3.sha_displayed", has(syncHtml,"622cbd8de1dc523f1285206e616f9694824fd3beea570a777c8c11c9ebfc708e"),
         "sha显示="+has(syncHtml,"622cbd8de1dc523f1285206e616f9694824fd3beea570a777c8c11c9ebfc708e"), "展示声明/实测 sha", "secSync.innerHTML");
    // 三态：失配 / sha缺失 / 尺寸未知（只读 mutates 仅测试用，不落盘）
    var before = JSON.stringify(sem);
    var savedBytes = (typeof currentImageBytes!=="undefined") ? currentImageBytes : null;
    // 失配：翻转底图一个字节
    var mismatchHtml = null;
    guard("mismatch", function(){
      var b = new Uint8Array(savedBytes); b[10] = b[10] ^ 0xFF;
      currentImageBytes = b;
      mismatchHtml = QA.fn.renderSyncCheck(sem);
    });
    currentImageBytes = savedBytes;
    push("V3.mismatch", !!mismatchHtml && has(mismatchHtml,"sync-mismatch") && has(mismatchHtml,"几何改动可走图操作同步，内容改动需模型重新识别后重封装"),
         mismatchHtml?mismatchHtml.slice(0,200):"null", "失配→红 + 提示", "renderSyncCheck(翻转底图字节)");
    // sha 缺失
    var noShaSem = JSON.parse(JSON.stringify(sem)); delete noShaSem.image_ref.sha256;
    var noShaHtml = guard("nasha", function(){ return QA.fn.renderSyncCheck(noShaSem); });
    push("V3.missing_sha", !!noShaHtml && has(noShaHtml,"sync-missing") && has(noShaHtml,"声明缺失") && !has(noShaHtml,"sync-mismatch"),
         noShaHtml?noShaHtml.slice(0,180):"null", "sha缺失→黄软提示", "renderSyncCheck(删除sha256)");
    // 尺寸未知（w/h=0 用 jpeg 头）：声明 sha 设为实测值 → sha 一致但尺寸未知
    var jpegBytes = new Uint8Array([0xFF,0xD8,0xFF,0xE0,0,16,0,0]);
    var fakeSha = QA.fn.sha256Hex(jpegBytes);
    var dimUnknownSem = JSON.parse(JSON.stringify(sem));
    dimUnknownSem.image_ref.sha256 = fakeSha; dimUnknownSem.image_ref.width = 64; dimUnknownSem.image_ref.height = 64;
    var dimHtml = null;
    guard("dimUnknown", function(){ currentImageBytes = jpegBytes; dimHtml = QA.fn.renderSyncCheck(dimUnknownSem); });
    currentImageBytes = savedBytes;
    push("V3.dim_unknown_not_mismatch", !!dimHtml && has(dimHtml,"sync-missing") && has(dimHtml,"尺寸未知") && has(dimHtml,"不算失配") && !has(dimHtml,"sync-mismatch"),
         dimHtml?dimHtml.slice(0,220):"null", "w/h=0→未知不算失配", "renderSyncCheck(jpeg底图)");
    // 只读：currentSemantic 未被同步检查改动
    push("V3.readonly_semantic", typeof currentSemantic!=="undefined" && JSON.stringify(currentSemantic)===before,
         "changed="+(typeof currentSemantic!=="undefined" && JSON.stringify(currentSemantic)!==before), "currentSemantic 不变", "前后 JSON.stringify 对比");

    /* ---------- V4: SVG 导出 ---------- */
    // 真实点击 svgGenBtn（重新生成）
    guard("click svgGenBtn", function(){ document.getElementById("svgGenBtn").click(); });
    var svgText = (typeof currentSvgText!=="undefined") ? currentSvgText : ((document.getElementById("svgSource")||{}).value||"");
    push("V4.generated_nonempty", !!svgText && svgText.indexOf("<svg")===0,
         "len="+svgText.length+" head="+svgText.slice(0,60), "以<svg开头的源码", "currentSvgText");
    var rootAttrs = ["viewBox=\"0 0 1 1\"","data-sif-schema=\"1\"","data-schema-version=\"1.0.0\"","data-direction=\"export\"","data-exported-at=","data-source-sha256=\"","data-embed-image=\"false\""];
    var missRoot = rootAttrs.filter(function(a){return !has(svgText,a);});
    push("V4.root_attrs", missRoot.length===0, "missing="+JSON.stringify(missRoot), "根属性齐全", "svgText");
    // 节点顺序
    function pos(s){var i=svgText.indexOf(s);return i<0?999999:i;}
    var seq = [pos("<title>"),pos("<desc "),pos("id=\"provenance\""),pos("id=\"image_ref\""),pos("data-category=\"person\""),pos("data-category=\"face\""),pos("<text id=\"ocr0\""),pos("id=\"parts-o1\"")];
    var ordered = true; for (var si=0; si<seq.length-1; si++){ if(!(seq[si]<seq[si+1])) ordered=false; } if(seq[seq.length-1]>=999999) ordered=false;
    push("V4.node_order", ordered, JSON.stringify(seq), "title→desc→provenance→image_ref→objects→faces→ocr→parts-*", "indexOf 序列");
    // data-tags 空格拼接、过滤空白项、无逗号
    var tagsOut = QA.fn.svgArrayOfStringsJS ? QA.fn.svgArrayOfStringsJS(["street","has space","","outdoor","x\ty"]) : "null";
    push("V4.tags_space_join", tagsOut==="street outdoor", tagsOut, "street outdoor(空格拼接,过滤含空白项)", "svgArrayOfStringsJS(['street','has space','','outdoor','x\\ty'])");
    var descSeg = svgText.slice(pos("<desc "), pos("</desc>"));
    push("V4.tags_no_comma_in_svg", !has(descSeg,"data-tags=\"street,outdoor") && !/data-tags="[^"]*,/.test(descSeg),
         descSeg.slice(0,120), "data-tags 无逗号", "svgText desc 段");
    // bbox 浮点尾数消除
    var canon1 = QA.fn.svgCanonNumJS ? QA.fn.svgCanonNumJS(0.22000000000000003) : "null";
    var canon2 = QA.fn.svgCanonNumJS ? QA.fn.svgCanonNumJS(0.7-0.4) : "null";
    push("V4.float_trim", canon1==="0.22" && canon2==="0.3" && !has(svgText,"0.22000000000000003") && !has(svgText,"0.30000000000000004"),
         "canon(0.22000000000000003)="+canon1+" canon(0.7-0.4)="+canon2, "0.22 / 0.3 无长尾", "svgCanonNumJS + svgText");
    // 坐标映射: o1 coords_norm [0.12,0.18,0.34,0.82] → x=0.12 y=0.18 width=0.22 height=0.64
    var o1rect = (svgText.match(/<rect id="o1"[^>]*\/>/)||[""])[0];
    push("V4.bbox_mapping", has(o1rect,'x="0.12"') && has(o1rect,'y="0.18"') && has(o1rect,'width="0.22"') && has(o1rect,'height="0.64"'),
         o1rect, "x=0.12 y=0.18 w=0.22 h=0.64", "o1 rect");
    // XML 五字符转义
    var escOut = QA.fn.svgXmlEscapeJS ? QA.fn.svgXmlEscapeJS("&<>\"'") : "null";
    push("V4.xml_escape", escOut==="&amp;&lt;&gt;&quot;&apos;", escOut, "&amp;&lt;&gt;&quot;&apos;", "svgXmlEscapeJS('&<>\"\\'')");
    // 无内嵌底图 / 无 undefined/NaN
    push("V4.no_embed_no_undef", !has(svgText,"<image") && !has(svgText,"undefined") && !has(svgText,"NaN") && !has(svgText,"null"),
         "image="+has(svgText,"<image")+" undef="+has(svgText,"undefined")+" NaN="+has(svgText,"NaN")+" null="+has(svgText,"null"),
         "无image/undefined/NaN/null", "svgText");
    // data-source-sha256 = 前端紧凑 lexeme sha；并暴露给外部与 Rust 比对
    var rawText = QA.fn.rawSemanticJsonText ? QA.fn.rawSemanticJsonText() : "";
    var compact = QA.fn.compactJsonText ? QA.fn.compactJsonText(rawText) : "";
    var feSha = (QA.fn.sha256Hex && rawText) ? QA.fn.sha256Hex(new TextEncoder().encode(compact)) : "";
    var rootShaM = svgText.match(/data-source-sha256="([0-9a-f]{64})"/);
    var rootSha = rootShaM ? rootShaM[1] : "";
    push("V4.source_sha_consistent", !!feSha && feSha===rootSha,
         "frontend="+feSha+" root="+rootSha, "前端紧凑文本sha == 根属性", "rawSemanticJsonText→compact→sha256Hex");
    QA.svgText = svgText;
    QA.frontendSourceSha = rootSha;
    QA.rawCompact = compact;

    // 缺必备字段软提示不抛错
    var miss = guard("buildSvg-missing", function(){ return QA.fn.buildSvg({caption:{}}); });
    push("V4.missing_fields_soft", !!miss && miss.ok===false && miss.missing.length>0,
         miss?JSON.stringify(miss):"null", "ok=false + missing 列表(软提示)", "buildSvg({caption:{}})");
    guard("renderSvgPanel-missing", function(){ return renderSvgPanel({caption:{}}); });
    push("V4.missing_panel_soft", has(txt("svgStatus"),"无法导出") || has(txt("svgStatus"),"缺少"),
         txt("svgStatus").slice(0,160), "面板软提示不抛错", "svgStatus.innerHTML");
    // 恢复面板
    guard("restore", function(){ return renderSvgPanel(sem); });
    // 真实点击 preview / download 按钮不抛错
    var pvErr = null;
    guard("click svgPreviewBtn", function(){ document.getElementById("svgPreviewBtn").click(); });
    guard("click svgDownloadBtn", function(){ document.getElementById("svgDownloadBtn").click(); });

    /* ---------- V5: 普通样例软降级 ---------- */
    // sample.sif（无 x_object_parts，无 x_ai_encoding）
    var preErr = errs.length;
    guard("click demoBtn", function(){ document.getElementById("demoBtn").click(); });
    var sSem = (typeof currentSemantic!=="undefined")?currentSemantic:null;
    var sAi = txt("secAI"), sParts = txt("secParts"), sSync = txt("secSync");
    push("V5.sample.noThrow", errs.length===preErr, errs.slice(preErr).join(" | ")||"无异常", "renderAll 无抛错", "errs delta");
    push("V5.sample.aiDegrade", has(sAi,"x_ai_encoding") && has(sAi,"软降级"), "banner="+has(sAi,"软降级"), "AI 区软降级", "secAI.innerHTML");
    push("V5.sample.partsDegrade", has(sParts,"软降级") && has(sParts,"attributes"), "degrade="+has(sParts,"软降级"), "parts 区按 attributes 软降级", "secParts.innerHTML");
    // 既有功能未受影响：objects/bbox 与 FastRead
    push("V5.sample.bboxIntact", !!sSem && sSem.objects && sSem.objects.length===3 && sSem.objects[0].bbox_2d.coords_norm[0]===0.1,
         sSem&&sSem.objects?sSem.objects.length:"null", "3 objects 且 bbox 保留", "currentSemantic");
    var fastHtml=""; guard("runQuestion", function(){ runQuestion("描述这张图片"); fastHtml=txt("fastResult"); });
    push("V5.sample.fastread", !!fastHtml && fastHtml.length>20 && !has(fastHtml,"undefined"), "len="+fastHtml.length, "FastRead 仍可用", "fastResult.innerHTML");

    // sample_ai.sif（无 x_object_parts，有 x_ai_encoding）
    var preErr2 = errs.length;
    guard("click demoAiBtn", function(){ document.getElementById("demoAiBtn").click(); });
    var aSem = (typeof currentSemantic!=="undefined")?currentSemantic:null;
    var aParts = txt("secParts"), aAi = txt("secAI");
    push("V5.sample_ai.noThrow", errs.length===preErr2, errs.slice(preErr2).join(" | ")||"无异常", "renderAll 无抛错", "errs delta");
    push("V5.sample_ai.partsDegrade", has(aParts,"软降级") && has(aParts,"attributes"), "degrade="+has(aParts,"软降级"), "无 parts 块软降级", "secParts.innerHTML");
    push("V5.sample_ai.aiPresent", has(aAi,"generation_intent") || has(aAi,"生成意图"), "ai="+has(aAi,"generation_intent"), "AI 区仍展示意图", "secAI.innerHTML");

    QA.allErrors = errs;
    QA.done = true;

    // 写结果（把 < > & 转成 \u 转义，避免 dump-dom 序列化问题；中文保留）
    function safe(s){ return String(s).replace(/</g,"\\u003c").replace(/>/g,"\\u003e").replace(/&/g,"\\u0026"); }
    var out = document.createElement("pre");
    out.id = "qaOutput";
    out.textContent = safe(JSON.stringify({done:QA.done, errors:QA.allErrors, results:QA.results,
      frontendSourceSha:QA.frontendSourceSha, svgText:QA.svgText, rawCompact:QA.rawCompact}));
    document.body.appendChild(out);
  }

  if (typeof document!=="undefined"){
    if (document.readyState==="loading") document.addEventListener("DOMContentLoaded", function(){ setTimeout(run,0); });
    else setTimeout(run,0);
  }
})();
