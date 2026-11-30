// Pruebas de las validaciones de edificación (T-10, TESTING §3.1)
import { describe, expect, it } from 'vitest';
import {
  MAX_FLOORS,
  isValidFloors,
  toBuildingPayload,
  validateBuilding,
  validateCadastralCode,
} from './validation';

const valid = {
  cadastral_code: '760010100000000010001000000000',
  address: 'Cra 1 # 2-3',
  comuna: '3',
  neighborhood: 'San Antonio',
  sector: 'housing',
  floors: '2',
  is_insured: false,
  has_mortgage: true,
  has_leasing: false,
};

describe('validateCadastralCode', () => {
  it('acepta un código diligenciado', () => {
    expect(validateCadastralCode('76001ABC')).toBe('');
  });

  it.each(['', '   ', undefined, null])('rechaza %j (RF-02-01)', (code) => {
    expect(validateCadastralCode(code)).toBe('Escriba el código catastral.');
  });
});

describe('isValidFloors (RF-02-02 CA-4)', () => {
  it.each([1, '1', '2', 60, MAX_FLOORS])('acepta %j', (floors) => {
    expect(isValidFloors(floors)).toBe(true);
  });

  it.each([0, '0', -1, 1.5, '2.5', 'dos', '', null, undefined, MAX_FLOORS + 1])(
    'rechaza %j',
    (floors) => {
      expect(isValidFloors(floors)).toBe(false);
    },
  );
});

describe('validateBuilding', () => {
  it('acepta una edificación válida', () => {
    expect(validateBuilding(valid)).toEqual({});
  });

  it('acepta la comuna Rural (0)', () => {
    expect(validateBuilding({ ...valid, comuna: '0' })).toEqual({});
  });

  it('exige los campos obligatorios (RF-02-02 CA-1)', () => {
    const errors = validateBuilding({
      cadastral_code: ' ',
      address: '',
      comuna: '',
      neighborhood: '  ',
      sector: '',
      floors: '',
    });
    expect(Object.keys(errors).sort()).toEqual(
      ['address', 'cadastral_code', 'comuna', 'floors', 'neighborhood', 'sector'].sort(),
    );
  });

  it('marca los pisos menores que 1', () => {
    expect(validateBuilding({ ...valid, floors: '0' })).toEqual({
      floors: 'El número de pisos debe ser un entero mayor o igual a 1.',
    });
  });

  it('al editar no valida el código catastral (RF-02-03 CA-1)', () => {
    const { cadastral_code: _omit, ...withoutCode } = valid;
    expect(validateBuilding(withoutCode, { includeCode: false })).toEqual({});
  });
});

describe('toBuildingPayload', () => {
  it('quita espacios y convierte comuna y pisos a número', () => {
    const payload = toBuildingPayload({
      ...valid,
      cadastral_code: ' 76001ABC ',
      address: ' Cra 1 # 2-3 ',
      neighborhood: ' San Antonio ',
    });
    expect(payload).toEqual({
      cadastral_code: '76001ABC',
      address: 'Cra 1 # 2-3',
      comuna: 3,
      neighborhood: 'San Antonio',
      sector: 'housing',
      floors: 2,
      is_insured: false,
      has_mortgage: true,
      has_leasing: false,
    });
  });

  it('las coberturas son independientes (RN-08)', () => {
    const payload = toBuildingPayload({
      ...valid,
      is_insured: true,
      has_mortgage: false,
      has_leasing: true,
    });
    expect([payload.is_insured, payload.has_mortgage, payload.has_leasing]).toEqual([
      true,
      false,
      true,
    ]);
  });

  it('al editar no envía cadastral_code (RF-02-03 CA-1)', () => {
    expect(toBuildingPayload(valid, { includeCode: false })).not.toHaveProperty('cadastral_code');
  });
});
