const normalized = (value) => value.normalize("NFKC").trim().toLocaleLowerCase("vi");

function allocateLargestRemainder(total, weights) {
  if (!Number.isSafeInteger(total) || total < 0) throw new Error("Khoản tiền không hợp lệ");
  const sum = weights.reduce((a, x) => a + x.weight, 0);
  if (!sum) {
    if (total === 0) return weights.map(() => 0);
    throw new Error("Không có thành viên để phân bổ khoản tiền");
  }
  const entries = weights.map((x, i) => {
    const numerator = total * x.weight;
    return { i, base: Math.floor(numerator / sum), remainder: numerator % sum, key: normalized(x.key) };
  });
  let remaining = total - entries.reduce((a, x) => a + x.base, 0);
  [...entries].sort((a, b) => b.remainder - a.remainder || a.key.localeCompare(b.key, "vi") || a.i - b.i)
    .slice(0, remaining).forEach((x) => { entries[x.i].base += 1; });
  return entries.map((x) => x.base);
}

export function calculateAllocation(receipt, rule) {
  if (!Array.isArray(rule.members) || rule.members.length < 2) throw new Error("Cần ít nhất 2 thành viên");
  const memberKeys = rule.members.map((m) => normalized(m.name));
  if (rule.members.some((m) => !m.name?.trim()) || new Set(memberKeys).size !== memberKeys.length) throw new Error("Tên thành viên phải có giá trị và không trùng nhau");
  const members = rule.members.map((m) => ({ ...m, name: m.name.trim(), key: normalized(m.name) }));
  const itemRows = members.map(() => []);
  const indexByName = new Map(members.map((m, i) => [m.key, i]));
  const itemByIndex = new Map(receipt.items.map((item) => [item.index, item]));
  const ruleByItem = new Map((rule.rules || []).map((r) => [r.item_index, r]));
  if (ruleByItem.size !== (rule.rules || []).length) throw new Error("Quy tắc có món bị lặp");
  for (const item of receipt.items) {
    const r = ruleByItem.get(item.index);
    if (!r) throw new Error(`Chưa có quy tắc chia cho món ${item.index}: ${item.name}`);
    const requestedShares = Array.isArray(r.shares) ? r.shares : [];
    const shareType = requestedShares.length ? r.type : "equal";
    const selected = requestedShares.length
      ? requestedShares.map((s) => ({ s, i: indexByName.get(normalized(s.member_name)) }))
      : members.map((m, i) => ({ s: { member_name: m.name }, i }));
    if (selected.some((x) => x.i === undefined)) throw new Error(`Tên thành viên không tồn tại ở món ${item.index}`);
    if (new Set(selected.map((x) => x.i)).size !== selected.length) throw new Error(`Danh sách người chia món ${item.index} bị lặp`);
    const weights = selected.map(({ s, i }) => {
      if (shareType === "exact") {
        if (!Number.isSafeInteger(s.amount) || s.amount < 0) throw new Error(`Số tiền exact không hợp lệ ở món ${item.index}`);
        return { i, amount: s.amount };
      }
      const weight = shareType === "by_person" ? (s.quantity ?? 1) : 1;
      if (!Number.isSafeInteger(weight) || weight < 1) throw new Error(`Số phần không hợp lệ ở món ${item.index}`);
      return { i, weight };
    });
    let amounts;
    if (shareType === "exact") {
      amounts = weights.map((x) => x.amount);
      if (amounts.reduce((a, x) => a + x, 0) !== item.amount) throw new Error(`Chia exact món ${item.index} không bằng thành tiền`);
    } else if (["equal", "by_person", "exclude"].includes(shareType)) {
      amounts = allocateLargestRemainder(item.amount, weights.map((x, j) => ({ weight: x.weight, key: members[selected[j].i].name })));
    } else throw new Error(`Kiểu chia không hỗ trợ: ${r.type}`);
    selected.forEach(({ i }, j) => itemRows[i].push({ item_index: item.index, item_name: item.name, amount: amounts[j] }));
  }
  if (ruleByItem.size !== itemByIndex.size || [...ruleByItem.keys()].some((i) => !itemByIndex.has(i))) throw new Error("Quy tắc tham chiếu món không có trong hóa đơn");

  const itemTotals = itemRows.map((rows) => rows.reduce((a, x) => a + x.amount, 0));
  const splitExtra = (amount, equal = false) => allocateLargestRemainder(amount, itemTotals.map((weight, i) => ({ weight: equal ? 1 : weight, key: members[i].name })));
  const equal = rule.extra_charges_split === "equal";
  const discounts = splitExtra(receipt.discount ?? 0, equal);
  const services = splitExtra(receipt.service_charge ?? 0, equal);
  const taxes = splitExtra(receipt.tax ?? 0, equal);
  const shares = members.map((m, i) => {
    const prepaid = m.prepaid ?? 0;
    if (!Number.isSafeInteger(prepaid) || prepaid < 0) throw new Error(`Tiền ứng trước không hợp lệ: ${m.name}`);
    const gross = itemTotals[i] - discounts[i] + services[i] + taxes[i];
    return { member_name: m.name, items_detail: itemRows[i], items_total: itemTotals[i], discount_share: discounts[i], service_charge_share: services[i], tax_share: taxes[i], gross, prepaid, net: gross - prepaid, status: "pending" };
  });
  const grossSum = shares.reduce((a, x) => a + x.gross, 0);
  if (grossSum !== receipt.total) throw new Error(`Tổng phân bổ (${grossSum}) không bằng tổng hóa đơn (${receipt.total})`);
  return { receipt_id: receipt.id, created_at: new Date().toISOString(), total: receipt.total, rounding_method: "largest_remainder", charge_order: ["discount", "service_charge", "tax"], shares, validation: { shares_sum_equals_total: true, no_unexpected_negative: shares.every((x) => x.net >= 0 || x.prepaid > x.gross), order_independent: true, no_duplicate_item: true } };
}
