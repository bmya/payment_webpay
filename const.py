WEBPAY_MODE = [
    ('normal', 'Normal'),
    ('mall', 'Normal Mall'),
    ('oneclick', 'OneClick'),
    ('completa', 'Completa'),
]

WEBPAY_TRANSACCION_TYPE = [
    ('VD', 'Venta Debito'),
    ('VP', 'Venta Prepago'),
    ('VN', 'Venta Normal'),
    ('VC', 'Venta en cuotas'),
    ('SI', '3 cuotas sin interés'),
    ('S2', 'cuotas sin interés'),
    ('NC', 'N Cuotas sin interés'),
]

WEBPAY_STATUS = {
    'TSY': 'Autenticación Exitosa',
    'TSN': 'Autenticación Rechazada',
    'NP': 'No Participa, sin autenticación',
    'U3': 'Falla conexión, Autenticación Rechazada',
    'INV': 'Datos Inválidos',
    'A': 'Intentó',
    'CNP1': 'Comercio no participa',
    'EOP': 'Error operacional',
    'BNA': 'BIN no adherido',
    'ENA': 'Emisor no adherido'
}

WEBPAY_STATUS_CODE = {
    0: 'Transacción aprobada',
    -1: 'Tarjeta inválida',
    -2: 'Error de conexión',
    -3: 'Excede monto máximo',
    -4: 'Fecha de expiración inválida',
    -5: 'Problema en autenticación',
    -6: 'Rechazo general',
    -7: 'Tarjeta bloqueada',
    -8: 'Tarjeta vencida',
    -9: 'Transacción no soportada',
    -10: 'Problema en la transacción',
    -11: 'Excede límite de reintentos de rechazos'
}
