import { describe, expect, it } from 'vitest';
import { vehicleSearch } from './marque-search';

describe('Vehicle search', () => {
  it.each([
    ['efp', 'УАЗ-452', 'ЛуАЗ-969'],
    ['гфя469', 'УАЗ-469', 'КуАЗ-469'],
    ['kefp', 'ЛуАЗ-969', 'УАЗ-469'],
    ['vjcrdbx408', 'Москвич-408', 'Москвич-412'],
    ['ybdf', 'Niva', 'Универсал'],
    ['Нива', 'Niva', 'Станичная'],
    ['тшмф', 'Нива', 'Волга'],
    [';buekb', 'Жигули', 'УАЗ'],
    ['vfp', 'МАЗ-500', 'КамАЗ-500'],
    ['ufptkm', 'ГАЗель', 'ГАЗ-24'],
    ['ащкв', 'Ford', 'Bedford'],
    ['dfp 2102', 'ВАЗ-2102', 'ВАЗ-2101'],
    ['rfvfp', 'КамАЗ', 'МАЗ-500'],
    ['уАЗ', 'Автомобиль УАЗ-452В', 'ЛуАЗ-969'],
    ['UAZ', 'UAZ-469', 'KuAZ-985'],
    ['УAЗ469', 'UAZ 469Б', 'ЛуАЗ-469'],
    ['UАZ 469', 'УАЗ–469', 'УАЗ-452'],
    ['ЛуАЗ', 'ИЖ-ЛуАЗ-2717', 'УАЗ-452'],
    ['МАЗ', 'МАЗ-500А', 'КамАЗ-5320'],
    ['maz', 'MAZ 500', 'Москвич «Амазон»'],
    ['КамАЗ5320', 'КАМАЗ-5320', 'МАЗ-5320'],
    ['ИЖ', 'Иж-Москвич-412', 'Рефрижератор передвижной'],
    ['RAF', 'РАФ-2203', 'Traffic police'],
    ['ГАЗ', 'ГАЗель', 'Аварийная газовая служба'],
    ['ГАЗ', 'ПАЗ на шасси ГАЗ-52', 'Рунефтегаз'],
    ['ЗИЛ', 'Татра-ЗИЛ', 'Бензил'],
    ['ВАЗ2101', 'VAZ-2101', 'ВАЗ-2102'],
    ['рефриж', 'Рефрижератор', 'ИЖ-2125'],
    ['469', 'УАЗ-469', 'ЛуАЗ-969'],
    ['УАЗ.*', 'УАЗ.*', 'УАЗ-469'],
  ])('matches %s as a marque or a literal fragment', (q, yes, no) => {
    const matches = vehicleSearch(q);
    expect(matches(yes.toLowerCase())).toBe(true);
    expect(matches(no.toLowerCase())).toBe(false);
  });
  it('matches separate search terms in any order without admitting a suffix', () => {
    const matches = vehicleSearch('синий УАЗ', true);
    expect(matches('уаз 469 синий')).toBe(true);
    expect(matches('луаз 969 синий')).toBe(false);
  });
});
