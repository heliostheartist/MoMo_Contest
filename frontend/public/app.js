const $ = (s) => document.querySelector(s),
  fmt = (n) => new Intl.NumberFormat("vi-VN").format(n) + " đ";
function addRow(template, target) {
  const node = $(template).content.firstElementChild.cloneNode(true);
  node.querySelector(".remove").onclick = () => node.remove();
  $(target).append(node);
  return node;
}
$("#add-item").onclick = () => addRow("#item-template", "#items");
$("#add-member").onclick = () => addRow("#member-template", "#members");
addRow("#item-template", "#items");
addRow("#member-template", "#members");
addRow("#member-template", "#members");
const sample = {
  restaurant_name: "Quán Phở Hà Nội",
  items: [
    { name: "Phở bò tái", quantity: 2, unit_price: 55000, amount: 110000 },
    { name: "Phở bò chín", quantity: 1, unit_price: 55000, amount: 55000 },
    { name: "Gỏi cuốn", quantity: 2, unit_price: 30000, amount: 60000 },
    { name: "Bia Sài Gòn", quantity: 3, unit_price: 25000, amount: 75000 },
    { name: "Nước ngọt", quantity: 1, unit_price: 15000, amount: 15000 },
  ],
  subtotal: 315000,
  discount: 30000,
  service_charge: 15750,
  tax: 33075,
  total: 333825,
  total_printed: 333825,
};
function loadReceipt(data) {
  if (!data || !Array.isArray(data.items) || !data.items.length) throw Error("Hóa đơn mẫu không có món");
  $("#restaurant").value = data.restaurant_name || "";
  $("#items").replaceChildren();
  for (const item of data.items) {
    const row = addRow("#item-template", "#items");
    row.querySelector(".name").value = item.name || "";
    row.querySelector(".qty").value = item.quantity ?? 1;
    row.querySelector(".price").value = item.unit_price ?? item.amount ?? 0;
  }
  $("#discount").value = data.discount ?? 0;
  $("#service").value = data.service_charge ?? 0;
  $("#tax").value = data.tax ?? 0;
  $("#printed").value = data.total_printed ?? data.total ?? "";
}
$("#load-sample").onclick = () => {
  loadReceipt(sample);
  $("#status").textContent = "Đã nạp hóa đơn mẫu; bạn có thể sửa món và giá.";
};
$("#receipt-image").onchange = async (e) => {
  const file = e.target.files[0],
    status = $("#read-status");
  if (!file) return;
  status.className = "chip busy";
  status.textContent = "Đang đọc ảnh hóa đơn, đối chiếu phép cộng…";
  try {
    const data = new FormData();
    data.append("image", file, file.name);
    data.append("mode", "vote");
    const response = await fetch("/api/read", { method: "POST", body: data });
    const result = await response.json();
    if (!response.ok) throw Error(result.detail || result.message || result.error || "Không đọc được ảnh");
    const receipt = result.receipt_team;
    if (!receipt?.items?.length) throw Error("AI chưa trích xuất được nội dung hóa đơn");
    $("#restaurant").value = receipt.restaurant_name || "";
    $("#items").replaceChildren();
    for (const item of receipt.items) {
      const row = addRow("#item-template", "#items");
      row.querySelector(".name").value = item.name;
      row.querySelector(".qty").value = 1;
      row.querySelector(".price").value = item.amount;
    }
    $("#discount").value = receipt.discount || 0;
    $("#service").value = receipt.service_charge || 0;
    $("#tax").value = receipt.tax || 0;
    $("#printed").value = receipt.total_printed ?? receipt.total ?? "";
    status.textContent =
      (receipt.ready ? "Các phép cộng đều khớp. " : "Cần bạn kiểm tra: ") + (receipt.issues || []).join(" ");
    status.className = receipt.ready ? "chip ok" : "chip warn";
  } catch (err) {
    status.className = "chip warn";
    status.textContent = err.message || "Không đọc được ảnh";
  }
  e.target.value = "";
};
$("#receipt-gallery").onchange = $("#receipt-image").onchange;
function integer(el, label, { min = 0, optional = false } = {}) {
  if (optional && !el.value.trim()) return null;
  const n = Number(el.value);
  if (!Number.isSafeInteger(n) || n < min) throw Error(label + " phải là số nguyên " + (min ? "≥ " + min : "không âm"));
  return n;
}
function allocate(total, weights) {
  const sum = weights.reduce((a, x) => a + x.weight, 0);
  if (!sum) return weights.map(() => 0);
  const a = weights.map((x, i) => ({
    i,
    base: Math.floor((total * x.weight) / sum),
    rem: (total * x.weight) % sum,
    key: x.key.normalize("NFKC").trim().toLocaleLowerCase("vi"),
  }));
  let rest = total - a.reduce((s, x) => s + x.base, 0);
  [...a]
    .sort((x, y) => y.rem - x.rem || x.key.localeCompare(y.key, "vi"))
    .slice(0, rest)
    .forEach((x) => a[x.i].base++);
  return a.map((x) => x.base);
}
function localAllocation(receipt, members, equalExtra) {
  const detail = members.map(() => []);
  for (const item of receipt.items) {
    const selected = members
      .map((m, i) => ({ m, i }))
      .filter(
        ({ m }) =>
          !item.share_names.length ||
          item.share_names.some(
            (n) =>
              n.normalize("NFKC").trim().toLocaleLowerCase("vi") ===
              m.name.normalize("NFKC").trim().toLocaleLowerCase("vi"),
          ),
      );
    const parts = allocate(
      item.amount,
      selected.map(({ m }) => ({ weight: 1, key: m.name })),
    );
    parts.forEach((amount, j) => detail[selected[j].i].push({ item_index: item.index, item_name: item.name, amount }));
  }
  const totals = detail.map((rows) => rows.reduce((a, x) => a + x.amount, 0)),
    extra = (amount) =>
      allocate(
        amount,
        members.map((m, i) => ({ weight: equalExtra ? 1 : totals[i], key: m.name })),
      );
  const discounts = extra(receipt.discount || 0),
    services = extra(receipt.service_charge || 0),
    taxes = extra(receipt.tax || 0);
  return {
    shares: members.map((m, i) => {
      const gross = totals[i] - discounts[i] + services[i] + taxes[i];
      return {
        member_name: m.name,
        items_detail: detail[i],
        items_total: totals[i],
        discount_share: discounts[i],
        service_charge_share: services[i],
        tax_share: taxes[i],
        gross,
        prepaid: m.prepaid || 0,
        net: gross - (m.prepaid || 0),
      };
    }),
  };
}
$("#calculate").onclick = async () => {
  const btn = $("#calculate"),
    status = $("#status"),
    result = $("#result");
  btn.disabled = true;
  status.className = "muted";
  status.textContent = "Đang tính…";
  result.classList.add("hidden");
  try {
    const itemNodes = [...document.querySelectorAll("#items .item")],
      memberNodes = [...document.querySelectorAll("#members .member")];
    const items = itemNodes.map((n, i) => {
      const name = n.querySelector(".name").value.trim();
      if (!name) throw Error(`Nhập tên món thứ ${i + 1}`);
      const quantity = integer(n.querySelector(".qty"), "Số lượng", { min: 1 }),
        unit_price = integer(n.querySelector(".price"), "Đơn giá"),
        share_names = n
          .querySelector(".eaters")
          .value.split(",")
          .map((x) => x.trim())
          .filter(Boolean);
      return { name, quantity, unit_price, amount: quantity * unit_price, share_names };
    });
    if (!items.length) throw Error("Thêm ít nhất một món");
    if (items.some((x) => !Number.isSafeInteger(x.amount))) throw Error("Thành tiền vượt giới hạn số an toàn");
    const members = memberNodes.map((n, i) => {
      const name = n.querySelector(".name").value.trim();
      if (!name) throw Error(`Nhập tên thành viên thứ ${i + 1}`);
      return { name, prepaid: integer(n.querySelector(".prepaid"), "Tiền ứng trước") };
    });
    if (members.length < 2) throw Error("Cần ít nhất hai thành viên");
    if (new Set(members.map((m) => m.name.normalize("NFKC").trim().toLocaleLowerCase("vi"))).size !== members.length)
      throw Error("Tên thành viên không được trùng");
    const subtotal = items.reduce((s, x) => s + x.amount, 0),
      discount = integer($("#discount"), "Giảm giá"),
      service_charge = integer($("#service"), "Phí phục vụ"),
      tax = integer($("#tax"), "Thuế"),
      total = subtotal - discount + service_charge + tax;
    if (total < 0 || discount > subtotal) throw Error("Giảm giá hoặc tổng hóa đơn không hợp lệ");
    const input = {
      restaurant_name: $("#restaurant").value.trim() || null,
      items,
      subtotal,
      discount,
      service_charge,
      tax,
      total,
      total_printed: integer($("#printed"), "Tổng in trên hóa đơn", { optional: true }),
    };
    let receipt = {
        ...input,
        id: "local-" + crypto.randomUUID(),
        items: items.map((x, i) => ({ ...x, index: i + 1 })),
      },
      allocation,
      online = false;
    for (const item of items) {
      const normalizedNames = item.share_names.map((n) => n.normalize("NFKC").trim().toLocaleLowerCase("vi"));
      if (
        normalizedNames.some(
          (name) => !members.some((m) => m.name.normalize("NFKC").trim().toLocaleLowerCase("vi") === name),
        )
      )
        throw Error(`Tên người ăn không khớp danh sách thành viên ở món ${item.name}`);
      if (new Set(normalizedNames).size !== normalizedNames.length)
        throw Error(`Tên người ăn bị lặp ở món ${item.name}`);
    }
    try {
      const apiInput = { ...input, items: items.map(({ share_names, ...item }) => item) };
      const create = await fetch("/api/receipts", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(apiInput),
      });
      if (!create.ok) throw Error();
      const saved = await create.json();
      const rule = {
        members,
        rules: saved.items.map((item, i) => ({
          item_index: item.index,
          type: "equal",
          shares: (items[i].share_names.length
            ? members.filter((m) =>
                items[i].share_names.some(
                  (n) =>
                    n.normalize("NFKC").trim().toLocaleLowerCase("vi") ===
                    m.name.normalize("NFKC").trim().toLocaleLowerCase("vi"),
                ),
              )
            : members
          ).map((m) => ({ member_name: m.name })),
        })),
        extra_charges_split: $("#extra").value,
      };
      const response = await fetch(`/api/receipts/${saved.id}/allocation/preview`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(rule),
      });
      if (!response.ok) throw Error();
      receipt = saved;
      allocation = await response.json();
      online = true;
    } catch {
      allocation = localAllocation(receipt, members, $("#extra").value === "equal");
      try {
        localStorage.setItem("momo-demo-" + receipt.id, JSON.stringify({ receipt, allocation }));
      } catch {}
    }
    const sumOk = allocation.shares.reduce((x, s) => x + s.gross, 0) === receipt.total;
    result.innerHTML = `<h2 class="h"><span class="l"><span class="num">3</span>Mỗi người trả</span><span style="font-size:13px;font-weight:400;color:var(--muted)">${escapeHtml(receipt.restaurant_name || "Hóa đơn")}</span></h2>${allocation.shares.map((s, i) => `<div class="share"><span class="av" style="background:${COLORS[i % COLORS.length]}">${escapeHtml(initial(s.member_name))}</span><div class="who"><b>${escapeHtml(s.member_name)}</b>${s.prepaid ? `<small class="${s.net < 0 ? "back" : "pay"}">${s.net < 0 ? "Nhận lại " + fmt(-s.net) : "Còn chuyển " + fmt(s.net)}</small>` : "<small>Chuyển cho người trả bill</small>"}<details><summary>Chi tiết</summary><small>${s.prepaid ? `Đã trả trước ${fmt(s.prepaid)}<br>` : ""}Món ${fmt(s.items_total)}${s.discount_share ? `<br>Giảm giá −${fmt(s.discount_share)}` : ""}${s.service_charge_share ? `<br>Phí phục vụ +${fmt(s.service_charge_share)}` : ""}${s.tax_share ? `<br>Thuế +${fmt(s.tax_share)}` : ""}</small></details></div><span class="amt">${fmt(s.gross)}</span></div>`).join("")}${sumOk ? `<div class="chip ok"><svg class="ico"><use href="#i-check"/></svg><span>${allocation.shares.map((s) => new Intl.NumberFormat("vi-VN").format(s.gross)).join(" + ")} = ${fmt(receipt.total)}</span></div>` : ""}`;
    result.classList.remove("hidden");
    status.textContent = online ? "" : "Máy chủ chưa kết nối; đã tính trên thiết bị.";
    result.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    status.className = "error";
    status.textContent = e.message || "Có lỗi xảy ra";
  } finally {
    btn.disabled = false;
  }
};
function escapeHtml(v) {
  return String(v).replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
}

// Spoken or typed split description: the model turns it into rules, the server validates them, the form is filled for the user to confirm.
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
const ruleStatus = (t, err, busy) => {
  const el = $("#rule-status");
  el.textContent = t;
  el.className = "chip " + (busy ? "busy" : err ? "warn" : "ok");
};
const norm = (s) =>
  s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .trim()
    .toLowerCase();
function billTotal(items) {
  const printed = +$("#printed").value;
  if (printed) return printed;
  return (
    items.reduce((a, x) => a + x.amount, 0) -
    (+$("#discount").value || 0) +
    (+$("#service").value || 0) +
    (+$("#tax").value || 0)
  );
}
function memberRow(name) {
  const rows = [...document.querySelectorAll("#members .member")];
  return (
    rows.find((r) => norm(r.querySelector(".name").value) === norm(name)) ||
    rows.find((r) => !r.querySelector(".name").value.trim()) ||
    addRow("#member-template", "#members")
  );
}
async function applyRule() {
  const text = $("#rule-text").value.trim();
  if (!text) return ruleStatus("Hãy nói hoặc gõ cách chia trước.", true);
  const rows = [...document.querySelectorAll("#items .item")];
  const items = rows
    .map((r, i) => ({
      index: i + 1,
      name: r.querySelector(".name").value.trim(),
      amount: (+r.querySelector(".qty").value || 1) * (+r.querySelector(".price").value || 0),
    }))
    .filter((x) => x.name);
  const members = [...document.querySelectorAll("#members .member .name")].map((x) => x.value.trim()).filter(Boolean);
  $("#apply-rule").disabled = true;
  ruleStatus("Đang hiểu cách chia…", false, true);
  try {
    const res = await fetch("/api/rules", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ text, items, members, total: billTotal(items) }),
    });
    const r = await res.json();
    if (!res.ok) throw Error(r.detail || r.message || "Không hiểu được lời mô tả");
    for (const m of r.members) {
      const row = memberRow(m.name);
      row.querySelector(".name").value = m.name;
      row.querySelector(".prepaid").value = m.prepaid;
    }
    for (const it of r.items) {
      const row = rows[it.index - 1];
      if (row) row.querySelector(".eaters").value = it.eaters.join(", ");
    }
    if (r.extra_charges_split) $("#extra").value = r.extra_charges_split;
    ruleStatus(
      r.ready
        ? "Đã điền theo lời bạn. Kiểm tra lại rồi bấm Tính và chia."
        : "Đã điền phần rõ ràng. Cần làm rõ: " + r.questions.join(" "),
      !r.ready,
    );
    paint();
  } catch (e) {
    ruleStatus(e.message || "Không hiểu được lời mô tả", true);
  }
  $("#apply-rule").disabled = false;
}
$("#apply-rule").onclick = applyRule;
$("#mic").onclick = () => {
  if (!SR)
    return ruleStatus(
      "Trình duyệt này chưa hỗ trợ nhận giọng nói. Hãy gõ vào ô trên (Chrome hoặc Edge có hỗ trợ).",
      true,
    );
  const rec = new SR();
  rec.lang = "vi-VN";
  rec.interimResults = true;
  const base = $("#rule-text").value.trim();
  $("#mic").classList.add("listening");
  ruleStatus("Đang nghe: ai ăn món nào, ai đã trả trước…", false, true);
  rec.onresult = (e) => {
    $("#rule-text").value = (base ? base + " " : "") + [...e.results].map((x) => x[0].transcript).join(" ");
  };
  rec.onerror = (e) => ruleStatus("Không nghe được (" + e.error + "). Hãy thử lại hoặc gõ.", true);
  rec.onend = () => {
    $("#mic").classList.remove("listening");
    if ($("#rule-text").value.trim() !== base) applyRule();
  };
  rec.start();
};

// Presentation: member avatars, per-item amounts, total in the bottom bar.
const COLORS = ["#E5308C", "#2F6FED", "#13A35B", "#F08C00", "#7B2FF7", "#00A3B4"];
const initial = (n) => (n.trim()[0] || "?").toUpperCase();
function paint() {
  document.querySelectorAll("#members .member").forEach((m, i) => {
    const n = m.querySelector(".name").value,
      av = m.querySelector(".av");
    av.textContent = n.trim() ? initial(n) : "?";
    av.style.background = n.trim() ? COLORS[i % COLORS.length] : "#C8CDD6";
  });
  let sum = 0;
  document.querySelectorAll("#items .item").forEach((r) => {
    const v = (+r.querySelector(".qty").value || 0) * (+r.querySelector(".price").value || 0);
    sum += v;
    r.querySelector(".line").textContent = fmt(v);
  });
  const printed = +$("#printed").value;
  const named = [...document.querySelectorAll("#members .member .name")].filter((x) => x.value.trim()).length;
  $("#calculate").classList.toggle("off", !(sum > 0 && named >= 2));
  $("#total-view").textContent = fmt(
    printed || sum - (+$("#discount").value || 0) + (+$("#service").value || 0) + (+$("#tax").value || 0),
  );
}
document.addEventListener("input", paint);
for (const id of ["#items", "#members"])
  new MutationObserver(paint).observe(document.querySelector(id), { childList: true });
paint();
document.querySelectorAll(".sug button").forEach(
  (b) =>
    (b.onclick = () => {
      const t = $("#rule-text");
      t.value = (t.value.trim() ? t.value.trim() + " " : "") + b.dataset.say;
      t.focus();
    }),
);
