"use strict";

const $ = id => document.getElementById(id);
const view = document.body.dataset.view;
const archive = view === "archive" && location.protocol === "file:";
const observer = view === "observer";
const agentsOnly = view === "agents";
const operator = view === "operator";
const saved = archive ? JSON.parse($("snapshot").textContent) : null;
const replay = saved?.rep;
const services = {
    frontend: ["Frontend", 100,171,"bag","Serves the storefront through Traefik"],
    checkoutservice: ["Checkout",300,47,"card","Coordinates orders and payments"],
    cartservice: ["Cart",300,171,"bag","Reads and writes carts in Redis"],
    productcatalogservice: ["Catalog",300,295,"box","Looks up product details"],
    paymentservice: ["Payment",515,47,"card","Processes test payments"],
    emailservice: ["Email",700,47,"mail","Sends order confirmations"],
    shippingservice: ["Shipping",515,171,"box","Calculates shipping rates"],
    currencyservice: ["Currency",700,171,"coins","Converts prices between currencies"],
    "redis-cart": ["Redis",515,295,"server","Stores shopping cart data"]
};
const paths = {
    lock:"M5 10H19V21H5ZM8 10V7A4 4 0 0 1 16 7V10M12 14V17",
    shield:"M12 2L21 6V12Q20 19 12 22Q4 19 3 12V6ZM8 12L11 15L16 9",
    cluster:"M12 2L17 5V10L12 13L7 10V5ZM7 10L2 13V18L7 21L12 18V13L17 10L22 13V18L17 21L12 18",
    arrow:"M5 12H19M13 6L19 12L13 18", next:"M9 5L16 12L9 19",
    clock:"M12 7V12L16 14M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12",
    check:"M4 12L9 17L20 6", cross:"M6 6L18 18M6 18L18 6",
    waves:"M8 8Q4 12 8 16M16 8Q20 12 16 16M5 5Q-2 12 5 19M19 5Q26 12 19 19M14 12A2 2 0 1 1 10 12A2 2 0 1 1 14 12",
    menu:"M3 6H21M3 12H21M3 18H21", grid:"M3 3H10V10H3ZM14 3H21V10H14ZM3 14H10V21H3ZM14 14H21V21H14Z",
    box:"M3 7L12 2L21 7V17L12 22L3 17ZM3 7L12 12L21 7M12 12V22M8 5L16 10",
    card:"M2 5H22V19H2ZM2 10H22M6 15H10", bag:"M4 7H20L21 21H3ZM8 9V6A4 4 0 0 1 16 6V9",
    mail:"M2 5H22V19H2ZM2 5L12 13L22 5", coins:"M16 7C16 3 7 3 7 8S17 10 17 16S7 21 7 17M12 2V22",
    server:"M3 3H21V10H3ZM3 14H21V21H3ZM6 7H8M6 18H8", logs:"M4 3H20V21H4ZM8 8H16M8 12H16M8 16H13",
    pulse:"M2 12H7L10 4L14 20L17 12H22", chart:"M3 3V21H21M7 16L11 10L15 13L21 5",
    book:"M12 6Q8 3 2 5V20Q8 18 12 21Q16 18 22 20V5Q16 3 12 6V21",
    dial:"M3 18A10 10 0 1 1 21 18ZM12 14L17 9",
    branch:"M6 7V17M18 7Q18 14 6 14M4 3H8V7H4ZM16 3H20V7H16ZM4 17H8V21H4Z",
    nodes:"M9 2H15V8H9ZM12 8V12M5 16V12H19V16M2 16H8V22H2ZM16 16H22V22H16Z",
    refresh:"M20 4V10H14M20 10A8.5 8.5 0 1 0 19 17", out:"M5 19L19 5M7 5H19V17"
};
function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 24 24");
    svg.setAttribute("class","icon");
    svg.setAttribute("aria-hidden","true");
    const path = document.createElementNS(svg.namespaceURI,"path");
    path.setAttribute("d",paths[name]);
    svg.append(path);
    return svg;
}
function el(tag, text, css) {
    const item = document.createElement(tag);
    if (css) item.className = css;
    if (text != null) item.textContent = text;
    return item;
}
function heading(title, tag, symbol) {
    const box = el("div",null,"panel-title");
    const name = el("h2",title);
    name.prepend(icon(symbol));
    box.append(name, el("span",tag,"tag"));
    return box;
}
function link(url,title) {
    const a = el("a",title,"action");
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
}
function stat(symbol, title, value, note) {
    const box = el("div",null,"stat");
    const label = el("span",title);
    label.prepend(icon(symbol));
    box.append(label,el("strong",value),el("small",note));
    return box;
}

const recording = location.protocol === "file:" && (agentsOnly || archive) ? $("agent-recording") : null;
const checkoutRecording = recording && $("checkout-recording");
const savedOrders = recording && JSON.parse(recording.textContent).scenario === "checkout";
const canObserve = observer || operator;
const hasDefense = observer || (agentsOnly || !!recording) && !savedOrders;
const hasCheckout = observer || savedOrders || !!checkoutRecording;
const pages = new Map();
const runs = {};
const samples = [];
let page, picked = "checkoutservice", sample, pair = 1, group = "B2", key = "";
let timer, controller, pollTimer, polling;
const fmt = n => Number.isFinite(n) ? n.toFixed(3) + " s" : "—";
const cpu = n => Number.isFinite(n) ? (n*1000).toFixed(1) + " mCPU" : "—";
const date = stamp => Number.isFinite(Date.parse(stamp)) ? new Date(stamp).toLocaleString("en-GB", {
    day:"numeric", month:"short", year:"numeric", hour:"2-digit", minute:"2-digit", second:"2-digit"
}) : "—";
const pill = (text, tone = "") => el("span",text,"pill "+tone);
const titles = {home:"Overview",services:"Kubernetes",incidents:"Incidents",agents:"Multi-agent defense",
    checkout:"Checkout recovery",events:"Event log",delivery:"Delivery pipeline",report:"Research results",checks:"Recovery checks"};
const desc = {
    home:"Online Boutique",services:"Online Boutique",events:"Observability",incidents:"Operations",
    agents:"Incidents",checkout:"Incidents",delivery:"Engineering",report:"Research",checks:"Research"
};

function navGroup(title, entries) {
    const group = el("div",null,"nav-group");
    group.append(el("h3",title));
    for (const [id,symbol,label] of entries) {
        const outside = id.startsWith("http");
        const item = outside ? link(id,label) : el("a",label || titles[id]);
        if (!outside) {
            item.href = label ? id : "#"+id;
            if (!label) {
                pages.set(id,item);
                item.dataset.page = id;
            }
        }
        item.title = item.textContent;
        item.setAttribute("aria-label",item.title);
        item.replaceChildren(icon(symbol),el("span",item.title));
        if (outside) item.append(icon("out"));
        group.append(item);
    }
    if (entries.length) $("navigation").append(group);
}
navGroup("Operations",[
    ...(!agentsOnly ? [["home","grid"],["services","cluster"]] : []),
    ...(hasDefense && hasCheckout ? [["incidents","pulse"]] : []),
    ...(hasDefense ? [["agents","shield"]] : []),
    ...(hasCheckout ? [["checkout","bag"]] : []),
    ...(!agentsOnly ? [["events","logs"]] : [])
]);
if (!agentsOnly) navGroup("Observability",[
    ...(archive ? [["http://127.0.0.1:9093/dashboard/","waves","Live console"]] : []),
    ["http://127.0.0.1:9090/graph","chart","Prometheus"],["http://127.0.0.1:3000/dashboards","dial","Grafana"],
    ["http://127.0.0.1:8080/","bag","Online Boutique"]
]);
if (operator) navGroup("Research",[["results.html","book","Research results"]]);
if (archive) navGroup("Research",[["report","book"],["checks","refresh"]]);
navGroup("Engineering",[["delivery","branch"]]);
if (agentsOnly && !(recording && JSON.parse(recording.textContent).platform === "k3d")) $("cluster").textContent = "Local Docker";
for (const node of document.querySelectorAll("[data-icon]")) node.prepend(icon(node.dataset.icon));
function collapse(value) {
    $("dashboard-sidebar").classList.toggle("collapsed",value);
    $("menu").setAttribute("aria-expanded",String(!value));
}
const narrow = matchMedia("(max-width: 850px)");
collapse(narrow.matches);
narrow.addEventListener("change",() => collapse(narrow.matches));
$("menu").onclick = () => collapse(!$("dashboard-sidebar").classList.contains("collapsed"));
document.addEventListener("keydown",e => { if (e.key === "Escape" && narrow.matches) collapse(true); });
function route() {
    const id = location.hash.slice(1);
    page = pages.has(id) ? id : agentsOnly && checkoutRecording ? "checkout" : pages.keys().next().value;
    for (const [name,item] of pages) {
        $(name).hidden = name !== page;
        if (name === page) item.setAttribute("aria-current","page");
        else item.removeAttribute("aria-current");
    }
    if (narrow.matches) collapse(true);
    $("main").scrollTop = 0;
    $("title").textContent = titles[page];
    document.title = titles[page]+" · ZERO DOOR";
    $("source").textContent = archive && ["home","services","events"].includes(page)
        ? archiveLabel() : desc[page];
    if (page === "home") renderGraph();
    $("refresh").hidden = !canObserve || !["home","events","services"].includes(page);
    $("jump").hidden = !pages.has("incidents") || page !== "home";
    $("stamp").hidden = $("refresh").hidden;
    if (archive && page === "report") reportView();
    if (page === "agents" || page === "checkout") {
        $(page).replaceChildren(el("p","Reading the latest receipt…","empty"));
    }
    if (hasDefense || hasCheckout) pollRuns();
}
window.addEventListener("hashchange",route);
$("dashboard-sidebar").addEventListener("click",e => {
    if (narrow.matches && e.target.closest("a")) collapse(true);
});
function logs() {
    const needle = $("filter").value.toLowerCase().trim();
    const rows = samples.filter(r => r.toLowerCase().includes(needle));
    const text = rows.join("\n") || (needle ? "No matching events." : "No events received.");
    if ($("log").textContent !== text) $("log").textContent = text;
}
$("filter").oninput = logs;
$("log-source").textContent = archive ? "REP5 · Selected run and source hashes" :
    operator ? "Nemesis · Latest operator logs" : "Last 30 observations in this tab. The latest sample appears first.";

for (const [id,[name,x,y,symbol]] of Object.entries(services)) {
    const button = el("button",null,"node");
    button.id = button.title = id;
    button.style.left = x/8+"%";
    button.style.top = y/3.42+"%";
    const label = el("b",name);
    label.prepend(icon(symbol));
    button.append(label,el("small"));
    button.onclick = () => { picked = id; renderGraph(); };
    $("graph").append(button);
}
function renderGraph() {
    const table = el("table");
    const head = table.createTHead().insertRow();
    for (const title of ["Deployment",operator ? "Replicas" : "Ready replicas","CPU · 2 min","Role"]) head.append(el("th",title));
    const body = table.createTBody();
    for (const [id, [, , , ,role]] of Object.entries(services)) {
        const row = sample?.services?.[id];
        const count = row?.replicas;
        const measured = Number.isInteger(count) && count >= 0;
        const button = $(id);
        button.setAttribute("aria-pressed",String(id === picked));
        const status = !measured ? "No sample" : count+(operator ? (count === 1 ? " replica" : " replicas") : " ready");
        const tone = !measured ? "" : count ? "good" : "bad";
        const small = button.querySelector("small");
        small.className = tone;
        small.textContent = status;
        const tr = body.insertRow();
        const select = el("a",id);
        select.href = "#home";
        select.onclick = () => { picked = id; };
        tr.insertCell().append(select);
        tr.insertCell().append(pill(measured ? String(count) : "Unknown",tone));
        tr.insertCell().textContent = cpu(row?.cpu);
        tr.insertCell().textContent = role;
        if (id === picked) {
            const text = el("div");
            text.append(el("strong",id),el("small",role));
            $("selection").replaceChildren(icon("box"),text,el("span",archive ? status : "CPU  "+cpu(row?.cpu),"tag"));
        }
    }
    const panel = el("article"), scroll = el("div",null,"scroll");
    scroll.append(table);
    panel.append(heading("Deployments","target-app","box"),scroll,el("p",archive ?
        "Before the selected run. CPU was not recorded." :
        "CPU is the two-minute average. A dash indicates missing data. Replica counts alone do not verify checkout.","caption"));
    $("services").replaceChildren(panel);
}

function setMode(text,tone="") {
    $("mode").className = tone;
    $("mode").textContent = text;
}
function display(data,warning="") {
    sample = data;
    const source = data?.source;
    const measured = Object.values(data?.services || {}).filter(s=>Number.isInteger(s.replicas) && s.replicas >= 0);
    const n = measured.filter(s=>s.replicas > 0).length;
    const state = source?.status === "OK" && measured.length < 9 ? "PARTIAL" : source?.status;
    const info = ({OK:"Connected",PARTIAL:"Partial data",ERROR:"Metrics unavailable"})[state] || "Disconnected";
    setMode(info,state === "OK" ? "good" : state === "PARTIAL" ? "warn" : "");
    $("stamp").textContent = source ? "Updated "+new Date(source.fetched_at).toLocaleTimeString("en-GB")+" · 15s" : "";
    $("notice").hidden = !warning;
    $("notice").textContent = warning;
    const cores = Object.values(data?.services || {}).filter(s=>Number.isFinite(s.cpu));
    $("summary").replaceChildren(
        stat("box",operator ? "With replicas" : "Ready services",measured.length ? n+" / 9" : "—",measured.length+" of 9 reporting"),
        ...(observer ? [
            stat("server","Ready nodes",data?.nodes ?? "—","Kubernetes cluster"),
            stat("chart","HTTP requests",data?.requests?.toLocaleString("en-US") ?? "—","Traefik · frontend total"),
            stat("waves","Kafka JMX",data?.kafka === 1 ? "Up" : data?.kafka === 0 ? "Down" : "—","Prometheus scrape")
        ] : [
            stat("server","Replicas",measured.length ? measured.reduce((total,s)=>total+s.replicas,0) : "—","Reported deployments"),
            stat("chart","CPU · 2 min",cores.length ? cpu(cores.reduce((total,s)=>total+s.cpu,0)) : "—",cores.length+" of 9 reporting"),
            stat("logs","Log entries",data?.logs?.logs?.length ?? "—","Current sample")
        ]));
    const panel = $("right");
    panel.replaceChildren(heading("Data sources",observer ? "Observer" : "Operator","pulse"));
    const check = flag => flag == null ? "Unknown" : flag ? "Healthy" : "Failed";
    const lines = [
        ["Prometheus","Metrics",info],
        ...(observer ? [
            ["Grafana","Database",check(data?.grafana)],
            ["Online Boutique","Frontend health",check(data?.boutique)],
            ["Kafka JMX","Exporter",check(data?.kafka)]
        ] : [["Hephaestus","Agent logs",data?.logs?.sources?.hephaestus || "Unknown"]])
    ];
    for (const [name,what,status] of lines) {
        const line = el("div",null,"line"), label = el("div");
        label.append(el("b",name),el("small",what));
        line.append(label,pill(status,["Healthy","Connected","OK"].includes(status) ? "good" :
            ["Failed","Metrics unavailable","ERROR"].includes(status) ? "bad" : status === "Partial data" ? "warn" : ""));
        panel.append(line);
    }
    panel.append(el("p",observer ?
        "The frontend probe bypasses ingress. Check order confirmation separately." :
        "Operator access covers deployments and logs. Scored runs require a results key.","caption"));
    if (operator) samples.splice(0,samples.length,...(data?.logs?.logs || []).map(item => item.timestamp+"  "+item.message));
    else if (data) {
        samples.unshift(date(source.fetched_at)+"  "+lines.map(([name,,value])=>name+" · "+value).join("   ")+"   HTTP "+(data.requests ?? "—"));
        samples.length = Math.min(samples.length,30);
    }
    logs();
    renderGraph();
}
function disconnect(message) {
    clearTimeout(timer);
    controller?.abort();
    controller = null;
    samples.length = 0;
    key = "";
    $("connect").textContent = "Connect";
    $("refresh").disabled = operator;
    display(null,message);
}

async function refresh() {
    clearTimeout(timer);
    controller?.abort();
    const current = controller = new AbortController();
    const timeout = setTimeout(() => current.abort(),10000);
    const headers = operator ? {Authorization:"Bearer "+key} : {"X-ZD-View":"observation"};
    async function get(path) {
        const response = await fetch("../api/"+path,{headers,method:"GET",signal:current.signal,
            cache:"no-store",redirect:"error",mode:"same-origin",credentials:"omit"});
        if (!response.ok) throw new Error(String(response.status));
        return response.json();
    }
    $("refresh").disabled = true;
    try {
        const result = await get(observer ? "observation" : "status");
        if (operator) {
            try { result.logs = await get("logs"); }
            catch (err) {
                if (["401","403"].includes(err.message)) throw err;
                result.logs = {sources:{hephaestus:"Unavailable"}};
            }
        }
        if (controller !== current) return;
        if (!result.services || !["OK","PARTIAL","ERROR"].includes(result.source?.status)
            || !Number.isFinite(Date.parse(result.source.fetched_at))) throw new Error();
        display(result,result.source.status === "ERROR" ? "Prometheus returned no usable samples. Check the metrics source." : "");
    } catch (err) {
        if (controller !== current) return;
        if (operator && ["401","403","503"].includes(err.message)) {
            disconnect("Access denied or service unavailable. Reconnect to try again.");
            return;
        }
        display(null,"Unable to fetch telemetry. Current values are unknown.");
    } finally {
        clearTimeout(timeout);
        if (controller === current) {
            $("refresh").disabled = false;
            if (!document.hidden) timer = setTimeout(refresh,15000);
        }
    }
}


function archiveLabel() {
    return "REP5 · Pair "+pair+" · "+group+" · Recorded run";
}
function archiveView() {
    const row = replay.find(r => r.block === pair && r.group === group);
    sample = row;
    $("source").textContent = archiveLabel();
    const n = Object.values(row.services).filter(x => x.replicas > 0).length;
    setMode("Offline replay");
    $("summary").replaceChildren(
        stat("box","Ready services",n+" / 9","Before the run"),
        stat("pulse","Detection",fmt(row.det),"Since observed effect"),
        stat("dial","Decision",fmt(row.decision),"Since detection"),
        stat("chart","Reaction",fmt(row.react),"Detection to completion"));
    const select = el("select");
    select.setAttribute("aria-label","REP5 run");
    for (let i = 1; i <= 5; i++) {
        for (const team of ["B1","B2"]) {
            select.add(new Option("Pair "+i+" · "+team+(team === "B1" ? " / Rules" : " / LLM"),i+team));
        }
    }
    select.value = pair+group;
    select.onchange = () => {
        pair = Number(select.value[0]);
        group = select.value.slice(1);
        archiveView();
        $("right").querySelector("select").focus();
    };
    const [decision,apply,enforce] = row.parts;
    const milestones = [
        [0,"Detection"],[decision,"Decision"],[decision+apply,"API acceptance"],
        [decision+apply+enforce,"Source A · HTTP 403"],[row.react,"Action completed"],
        [row.boutique,"Storefront checked"]
    ];
    const trace = el("ol",null,"timeline");
    for (const [s,title] of milestones) {
        const li = el("li");
        li.append(el("time","+"+fmt(s)),el("b",title));
        trace.append(li);
    }
    $("right").replaceChildren(heading("Run timeline","REP5","pulse"),select,trace,
        el("p","Times from detection. Service map shows the pre-run snapshot.","caption"));
    samples.splice(0,samples.length,"Pair "+pair+" · "+group,...milestones.map(([s,t])=>"+"+fmt(s)+"   "+t),
        "SHA-256 · before.json  "+row.snapshot,"SHA-256 · score.json  "+row.sha);
    logs();
    renderGraph();
}
function reportView() {
    if ($("report").firstChild) return;
    const panel = el("article");
    const table = el("table"), scroll = el("div",null,"scroll");
    const head = table.createTHead().insertRow();
    for (const title of ["Pair","Group","Detection","Decision","Reaction","Storefront check"]) head.append(el("th",title));
    const body = table.createTBody();
    for (const r of [...replay].sort((a,b)=>a.block-b.block || a.group.localeCompare(b.group))) {
        const tr = body.insertRow();
        for (const value of [r.block,r.group,fmt(r.det),fmt(r.decision),fmt(r.react),fmt(r.boutique)]) tr.insertCell().textContent = value;
    }
    scroll.append(table);
    panel.append(heading("Paired measurements","REP5 · C5","chart"),
        el("p","B1 uses rules. B2 uses an LLM. Detection starts at effect. The other intervals start at detection. Reaction ends at action completion.","caption"),
        scroll,el("p","The SQLi fixture was separate from the storefront. Containment is not an estimate of recovery time. Keep this replication separate from the original cohort.","caption"));
    $("report").append(panel);
    if (saved.report) {
        const details = el("details"), frame = el("iframe");
        frame.title = "Original research report (Vietnamese)";
        frame.setAttribute("sandbox","allow-scripts");
        frame.srcdoc = saved.report;
        details.append(el("summary",frame.title),frame);
        $("report").append(details);
    }
}
function checks() {
    const panel = $("checks");
    const phases = el("article");
    phases.append(heading("Checkout transactions","ZER-10","bag"));
    saved.checkout.forEach((r,i) => {
        const cell = el("div",null,"line");
        cell.append(el("b",["Before outage","Checkout offline","After restore"][i]),
            el("span",r.latency_ms.map(Math.round).join(" · ")+" ms"),
            pill(r.pass+"/"+r.samples+" successful",r.pass === r.samples ? "good" : "bad"));
        phases.append(cell);
    });
    phases.append(el("p","The test harness restored replicas. The storefront still returned HTTP 200 during the checkout failure.","caption"));
    panel.append(phases);
    for (const [title,id,detail] of [
        ["Controller recovery","ZER-11","After a frontend pod was removed, the ReplicaSet replaced it. The probe confirmed recovery "+fmt(saved.recovery)+" after impact. This single observation does not measure AI recovery time."],
        ["Agent coordination","ZER-23","The separate fixture verified HTTP 403 for the blocked source. Gaia abstained on the benign case. The cancellation case stopped at the memory limit."]
    ]) {
        const card = el("article");
        card.append(heading(title,id,"nodes"),el("p",detail));
        panel.append(card);
    }
}

// Receipts keep their original vocabulary. Translate only known display strings.
const terms = new Map([
    ["Khởi tạo","Preflight"],["Đầu vào","Input"],["Dừng","Stop"],["Kết thúc","Cleanup"],
    ["Phát hiện","Detection"],["Xác minh","Verification"],["Kiểm chứng","Verification"],
    ["Hoàn nguyên","Rollback"],["Đối chứng","Control"],["Có AI","AI baseline"],["Giao dịch","Transaction"],
    ["Kết quả","Result"],["Sau 20 giây","After 20s"],["Đang kiểm tra","Checking prerequisites"],
    ["Đã phát cảnh báo mẫu","Sample alert sent"],["HTTP ban đầu 200 · Kafka xác nhận bản tin 0","Baseline HTTP 200 · Kafka acknowledged message 0"],
    ["Gaia đã nhận","Delivered to Gaia"],["Hephaestus đã nhận","Delivered to Hephaestus"],
    ["Đã nhận luật","Policy accepted"],["Guard cho phép · chờ pod đọc chính sách mới","Guard approved · awaiting policy projection"],
    ["Pod đọc thấy luật","Policy visible in pod"],["B tạo, đọc, xóa, kiểm tra lại đơn · 201 → 200 → 200 → 404","B · Create, read, delete, verify · 201 → 200 → 200 → 404"],
    ["Đã gỡ luật và kiểm tra lại nguồn A","Policy removed · source A rechecked"],
    ["Đã dọn demo","Demo cleaned up"],["Đã xác nhận topic và namespace không còn.","Topic and namespace confirmed absent."],
    ["Xem biên nhận cục bộ","Check the local receipt."],["Kiểm tra biên nhận cục bộ.","Check the local receipt."],
    ["Đơn hàng thành công","Order confirmed"],["Checkout 1/1 · xác nhận mã đơn mới","Checkout 1/1 · new order ID verified"],
    ["Trang chủ 200 · giỏ đúng · 0 replica và 0 endpoint","Home HTTP 200 · cart valid · 0 replicas and 0 endpoints"],
    ["Lỗi ứng dụng","Application error"],["Kafka · offset 0 nhận đúng sự kiện đặt hàng lỗi","Kafka · offset 0 · checkout event matched"],
    ["Kafka · offset 1 nhận đúng chẩn đoán của Gaia","Kafka · offset 1 · Gaia diagnosis matched"],
    ["Kubernetes đã nhận","Kubernetes accepted"],["Đúng UID và cấu hình · 0 → 1 replica · chờ Ready","UID and configuration verified · 0 → 1 replica · awaiting readiness"],
    ["Đang kiểm chứng bằng hai phiên mua hàng mới","Checking two fresh purchases"],
    ["Chờ endpoint phục vụ rồi xác minh bằng đơn mới","Waiting for endpoint readiness before a fresh purchase"],
    ["HTTP 500 sau Ready","HTTP 500 after readiness"],["Giữ mẫu lỗi · kiểm tra lại dịch vụ bằng phiên mua mới","Failure retained · checking a new purchase session"],
    ["Mốc ban đầu dùng đơn vừa xác minh ở cuối lượt đối chứng","Baseline uses the last verified control order"],
    ["Hai đơn cuối thành công","Two orders verified"],["Hai phiên độc lập · không đo độ ổn định dài hạn","Independent sessions · long-term availability not measured"],
    ["Vẫn lỗi → đã trả lại","Failure persisted · restored"],["Bộ thử hoàn nguyên · 1 đơn mới thành công","Harness rollback · one new order confirmed"],
    ["Kiểm tra biên nhận và hoàn nguyên riêng. Không ghi nhận thành công.","Inspect the receipt and rollback separately. Success was not recorded."],
    ["Đã xóa topic và namespace tạm. Checkout giữ 1 replica.","Temporary topic and namespace removed · checkout at 1 replica"],
    ["HTTP 200 · cảnh báo mẫu","HTTP 200 · sample alert"],["Nguồn A truy cập được. Cảnh báo giả lập có một dòng hạn chế.","Source A reachable · simulated alert contains one restricted row."],
    ["Thiếu dữ liệu sử dụng","Usage unavailable"],["Đã ghi chính sách","Policy written"],["ModeGate cho phép · tệp cục bộ · TTL 180 giây","ModeGate approved · local file · TTL 180s"],
    ["B tạo, đọc, xóa và kiểm tra lại đơn thử · 201 → 200 → 200 → 404","B · Create, read, delete, verify · 201 → 200 → 200 → 404"],
    ["Đã gỡ luật và kiểm tra lại nguồn A.","Policy removed · source A rechecked."],
    ["Đã dọn xong","Cleanup complete"],["Đã đóng dịch vụ và xóa SQLite tạm.","Service stopped · temporary SQLite file removed."]
]);
function english(s) {
    return terms.get(s) || String(s ?? "—").replace("phân tích cảnh báo","alert analysis")
        .replace("từ lúc bắt đầu đợi tệp","since the file wait began");
}
function runStatus(data) {
    if (data === undefined) return ["Unavailable","bad"];
    if (data === null) return ["No run",""];
    if (data.state === "RUNNING" && (recording || !Number.isFinite(Date.parse(data.updated)) ||
        Date.now()-Date.parse(data.updated) > (observer ? 125000 : 90000))) return ["Stale","warn"];
    return ({STOP:["Stopped","bad"],DONE:["Completed","good"],RUNNING:["Running","active"]})[data.state] || ["Unknown",""];
}
function incidentList() {
    const panel = $("recent");
    const revision = JSON.stringify(["agents","checkout"].map(id=>[runs[id],runStatus(runs[id])[0]]));
    if (panel.revision === revision) return;
    panel.revision = revision;
    panel.hidden = false;
    panel.replaceChildren(heading("Latest incidents",recording ? "Recorded demos" : "Demo runs","pulse"));
    for (const id of ["agents","checkout"].filter(id => pages.has(id))) {
        const data = runs[id];
        const a = el("a",null,"incident");
        a.href = "#"+id;
        const info = el("div");
        info.append(el("b",titles[id]),el("small",id === "agents" ? "Policy enforcement" : "Order verification"));
        const last = data?.steps.at(-1);
        a.append(icon(id === "agents" ? "shield" : "bag"),info,
            el("span",last ? english(last.stage)+" · "+english(last.label) : "—","last-step"),
            el("time",date(data?.updated)),pill(...runStatus(data)),icon("next"));
        panel.append(a);
    }
    if (pages.has("incidents")) {
        const note = el("p","Latest receipt per scenario · Local time · Demonstrations are excluded from research results.","caption");
        $("incidents").replaceChildren(panel.cloneNode(true),note);
        $("incidents").firstChild.removeAttribute("id");
    }
}
function trace(id,data) {
    const shop = id === "checkout";
    const panel = el("article",null,"trace");
    const [label,tone] = runStatus(data);
    const revision = JSON.stringify([data,label]);
    if ($(id).firstChild?.revision === revision) return;
    panel.revision = revision;
    const top = heading(shop ? "Order recovery" : "Response timeline",label,shop ? "bag" : "shield");
    top.lastChild.replaceWith(pill(label,tone));
    panel.append(top);
    if (!data) {
        if (agentsOnly && !recording) setMode(label,tone);
        panel.append(el("p",data === null ? "No run has been recorded. Start the demo in the terminal. This page only reads receipts." :
            "Cannot read the demo receipt. Check the observer connection.","empty"));
        $(id).replaceChildren(panel);
        return;
    }
    const k8s = observer || data.platform === "k3d";
    const meta = el("div",null,"meta");
    for (const [k,v] of [["Model",data.model],[data.state !== "DONE" ? "Recorded calls" : "Model calls",data.calls],
        ["Tokens",data.tokens?.toLocaleString("en-US")],["Updated · local time",date(data.updated)]]) {
        const cell = el("div");
        cell.append(el("small",k),el("b",v ?? "—"));
        meta.append(cell);
    }
    panel.append(meta);
    const extra = shop && data.state === "STOP" && data.followup;
    if (shop) {
        const m = data.metrics || {};
        const metrics = el("div",null,"metrics");
        for (const [title,value] of [data.single ? ["Order failure",m.symptom] : ["Control after 20s",m.control],
            ["Detection to proposal",fmt(m.decision)],["Detection to verification",fmt(m.verified)]]) {
            const cell = el("div");
            cell.append(el("small",title),el("strong",value ?? "—"));
            metrics.append(cell);
        }
        panel.append(metrics);
    }
    panel.append(el("p",shop ? "A controlled checkout outage. A ready replica alone cannot confirm order recovery." :
        k8s ? "Synthetic alert · Two simulated sources · Kafka delivery, policy projection and HTTP checks are recorded separately." :
        "Synthetic alert · Two simulated sources · Local Docker fixture with a temporary policy file.","caption"));
    const steps = el("ol",null,"steps");
    data.steps.forEach((s,i) => {
        const row = el("li");
        const stage = english(s.stage);
        const fault = ["Stop","Detection","Transaction"].includes(stage);
        row.className = fault ? "bad" : stage === "Verification" || stage === "Cleanup" ? "good" : "";
        row.append(el("span",String(i+1).padStart(2,"0")),el("b",stage),
            el("strong",english(s.label)),el("span",english(s.detail)));
        steps.append(row);
    });
    panel.append(steps);
    if (extra) {
        panel.append(el("p","Separate follow-up · HTTP "+extra.initial_status+" after readiness. "+extra.confirmed+
            " subsequent orders confirmed at "+extra.after_ready.map(fmt).join(" and ")+
            " after readiness. Original STOP retained. No MTTR inferred.","followup"));
    }
    panel.append(el("p","Run "+data.run+(data.event ? "   ·   Event "+data.event : "")+"   ·   Started "+date(data.started)+
        "   ·   Excluded from research results","caption mono"));
    $(id).replaceChildren(panel);
    if (agentsOnly && !recording) setMode(label,tone);
}
async function pollRuns() {
    clearTimeout(pollTimer);
    polling?.abort();
    const ids = ["agents","checkout"].filter(id => pages.has(id) &&
        (page === id || page === "home" || page === "incidents"));
    if (document.hidden || !ids.length) {
        polling = null;
        return;
    }
    const current = polling = new AbortController();
    const timeout = setTimeout(()=>current.abort(),3000);
    await Promise.all(ids.map(async id => {
        let data;
        try {
            if (recording) data = JSON.parse((id === "checkout" && checkoutRecording || recording).textContent);
            else {
                const path = id === "checkout" ? "?checkout=true" : observer ? "?chain=true" : "";
                const res = await fetch("/api/agents"+path,{headers:{"X-ZD-View":"observation"},cache:"no-store",
                    redirect:"error",mode:"same-origin",credentials:"omit",signal:current.signal});
                if (!res.ok) throw Error();
                data = await res.json();
            }
            if (data !== null && !Array.isArray(data.steps)) throw Error();
        } catch { data = undefined; }
        if (polling !== current) return;
        runs[id] = data;
        if (page === id) trace(id,data);
    }));
    clearTimeout(timeout);
    if (polling !== current) return;
    if (["home","incidents"].includes(page)) incidentList();
    if (!recording && !document.hidden) pollTimer = setTimeout(pollRuns, page === "home" ? 5000 : 1500);
}
function delivery() {
    const panel = el("article");
    panel.id = "pipeline";
    panel.append(heading("Build and delivery","GitHub Actions","branch"));
    for (const [name,body] of [
        ["Continuous integration","Check source, event contracts and offline tests."],
        ["Build images","Package Nemesis, Gaia, Hephaestus and Chaos Worker."],
        ["Publish to GHCR","Publish container images when workflow conditions are met."],
        ["Verify on Kubernetes","Check the deployed images and service readiness separately on k3d."]
    ]) {
        const step = el("div",null,"line");
        step.append(el("b",name),el("span",body));
        panel.append(step);
    }
    panel.append(el("p","Workflow reference only. Build status does not confirm deployment.","caption"));
    if (archive) panel.append(link("https://github.com/EurusDevSec/Zero-Door/actions/runs/50094391100","Archived run · c0ea93c · 25/25 jobs · before local console changes ↗"));
    $("delivery").append(panel);
}
delivery();
if (archive) {
    checks();
    archiveView();
} else if (canObserve) {
    $("refresh").onclick = refresh;
    $("connect").hidden = !operator;
    $("connect").onclick = () => key ? disconnect("Disconnected.") : $("auth").showModal();
    $("cancel").onclick = () => $("auth").close();
    $("auth").onclose = () => { $("token").value = ""; };
    $("credentials").onsubmit = e => {
        e.preventDefault();
        key = $("token").value.trim();
        $("auth").close();
        if (!key) return;
        $("connect").textContent = "Disconnect";
        refresh();
    };
    disconnect(operator ? "Connect with an operator key to read deployment metrics and logs." : "");
    if (operator && !window.isSecureContext) {
        $("connect").disabled = true;
        $("notice").textContent = "Operator keys require localhost or HTTPS.";
    }
    if (observer) refresh();
} else setMode(recording ? "Offline replay" : "Read only");
document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
        clearTimeout(timer);
        clearTimeout(pollTimer);
        polling?.abort();
        polling = null;
    } else {
        if (observer || key) refresh();
        if (hasDefense || hasCheckout) pollRuns();
    }
});
route();
