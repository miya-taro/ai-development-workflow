export function calculate(quantity, unit_price) {
  if (quantity < 1 || quantity > 10) {
    return { code: 'E-QTY', total: 0 };
  }
  if (unit_price < 0 || unit_price > 10000) {
    return { code: 'E-PRICE', total: 0 };
  }
  const total = quantity * unit_price;
  if (total > 50000) {
    return { code: 'E-LIMIT', total: 0 };
  }
  return { code: 'OK', total };
}
