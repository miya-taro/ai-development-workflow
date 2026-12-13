import { calculate } from './quote.mjs';

document.querySelector('form').addEventListener('submit', event => {
  event.preventDefault();
  const fields = new FormData(event.currentTarget);
  const result = calculate(Number(fields.get('quantity')), Number(fields.get('unit_price')));
  document.querySelector('#code').textContent = result.code;
  document.querySelector('#total').textContent = result.total;
});
