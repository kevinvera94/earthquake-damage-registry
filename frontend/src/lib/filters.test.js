// Pruebas de los filtros de la consulta ⇄ query string (T-15, TESTING §3.1)
import { describe, expect, it } from 'vitest';
import {
  EMPTY_FILTERS,
  PAGE_SIZE,
  activeFilters,
  hasActiveFilters,
  pageNumbers,
  parseSearch,
  toApiQuery,
  toSearch,
  MAX_PAGE,
  totalPages,
} from './filters';

const someFilters = {
  ...EMPTY_FILTERS,
  comuna: '3',
  neighborhood: 'San Antonio',
  sticker: ['red', 'none'],
  is_insured: 'false',
  tenure: 'tenant',
  age_range: '60+',
};

describe('toSearch y parseSearch', () => {
  it('ida y vuelta conserva los filtros y la página', () => {
    expect(parseSearch(toSearch(someFilters, 3))).toEqual({ filters: someFilters, page: 3 });
  });

  it('ida y vuelta sin filtros', () => {
    expect(toSearch(EMPTY_FILTERS)).toBe('');
    expect(parseSearch('')).toEqual({ filters: EMPTY_FILTERS, page: 1 });
  });

  it('omite los filtros vacíos y la página 1', () => {
    expect(toSearch({ ...EMPTY_FILTERS, sector: 'health' }, 1)).toBe('?sector=health');
  });

  it('repite la clave para el sticker múltiple', () => {
    expect(toSearch({ ...EMPTY_FILTERS, sticker: ['red', 'none'] })).toBe(
      '?sticker=red&sticker=none',
    );
  });

  it('codifica valores con caracteres especiales (60+, espacios)', () => {
    const search = toSearch({ ...EMPTY_FILTERS, age_range: '60+', neighborhood: 'El Peñón' });
    expect(parseSearch(search).filters).toMatchObject({
      age_range: '60+',
      neighborhood: 'El Peñón',
    });
  });

  it('acepta un URLSearchParams', () => {
    expect(parseSearch(new URLSearchParams('comuna=0')).filters.comuna).toBe('0');
  });
});

describe('parseSearch', () => {
  it('ignora claves desconocidas, que la API rechazaría', () => {
    const { filters } = parseSearch('?comuna=3&utm_source=correo&stiker=red');
    expect(filters).toEqual({ ...EMPTY_FILTERS, comuna: '3' });
  });

  it.each([
    ['comuna', '99'],
    ['comuna', 'tres'],
    ['sector', 'salud'],
    ['is_insured', 'si'],
    ['tenure', 'inquilino'],
    ['age_range', '18-60'],
    ['special_condition', 'none'],
    ['population_type', 'civil'],
    ['inspected_from', '01/09/2026'],
    ['inspected_to', '2026-13-45'],
    ['neighborhood', 'x'.repeat(101)],
  ])('ignora un valor que la API rechazaría: %s=%s', (key, value) => {
    const params = new URLSearchParams({ [key]: value });
    expect(parseSearch(params).filters).toEqual(EMPTY_FILTERS);
  });

  it('acepta los valores de los catálogos, incluida la comuna rural (0)', () => {
    const { filters } = parseSearch('?comuna=0&sector=health&special_condition=special_need');
    expect(filters).toMatchObject({
      comuna: '0',
      sector: 'health',
      special_condition: 'special_need',
    });
  });

  it('limita la página al tope de la API', () => {
    expect(parseSearch('?page=200000').page).toBe(MAX_PAGE);
  });

  it('quita stickers inválidos, vacíos o repetidos', () => {
    expect(parseSearch('?sticker=red&sticker=purple&sticker=&sticker=red').filters.sticker).toEqual(
      ['red'],
    );
  });

  it('acepta "Sin inspeccionar" (none) junto a los colores', () => {
    expect(parseSearch('?sticker=none&sticker=green').filters.sticker).toEqual(['none', 'green']);
  });

  it('conserva los espacios mientras se escribe (la URL es la fuente de verdad)', () => {
    expect(parseSearch('?neighborhood=San%20').filters.neighborhood).toBe('San ');
  });

  it.each(['', '?page=0', '?page=-2', '?page=1.5', '?page=dos'])(
    'una página ausente o inválida es la 1: %s',
    (search) => {
      expect(parseSearch(search).page).toBe(1);
    },
  );
});

describe('activeFilters y hasActiveFilters', () => {
  it('deja solo los filtros con valor', () => {
    expect(activeFilters(someFilters)).toEqual({
      comuna: '3',
      neighborhood: 'San Antonio',
      sticker: ['red', 'none'],
      is_insured: 'false',
      tenure: 'tenant',
      age_range: '60+',
    });
  });

  it('"No" en cobertura es un filtro; vacío es "Indiferente"', () => {
    expect(hasActiveFilters({ ...EMPTY_FILTERS, has_leasing: 'false' })).toBe(true);
    expect(hasActiveFilters(EMPTY_FILTERS)).toBe(false);
  });
});

describe('toApiQuery', () => {
  it('envía los filtros con valor y la página de 20 (RF-04-02 CA-2)', () => {
    expect(toApiQuery({ ...EMPTY_FILTERS, sector: 'health' }, 2)).toEqual({
      sector: 'health',
      page: 2,
      page_size: PAGE_SIZE,
    });
    expect(PAGE_SIZE).toBe(20);
  });

  it('recorta los textos y descarta los que solo tienen espacios', () => {
    expect(
      toApiQuery({ ...EMPTY_FILTERS, neighborhood: ' Granada ', cadastral_code: '   ' }),
    ).toEqual({ neighborhood: 'Granada', page: 1, page_size: 20 });
  });

  it('sin filtros pide la primera página de todas (RF-04-01 CA-3)', () => {
    expect(toApiQuery(EMPTY_FILTERS)).toEqual({ page: 1, page_size: 20 });
  });
});

describe('totalPages y pageNumbers', () => {
  it.each([
    [0, 1],
    [1, 1],
    [20, 1],
    [21, 2],
    [6043, 303],
  ])('%i resultados → %i páginas', (total, pages) => {
    expect(totalPages(total)).toBe(pages);
  });

  it.each([
    [1, 1, [1]],
    [1, 3, [1, 2, 3]],
    [1, 10, [1, 2, null, 10]],
    [5, 10, [1, null, 4, 5, 6, null, 10]],
    [10, 10, [1, null, 9, 10]],
    [3, 10, [1, 2, 3, 4, null, 10]],
  ])('página %i de %i → %j', (current, pages, expected) => {
    expect(pageNumbers(current, pages)).toEqual(expected);
  });
});
