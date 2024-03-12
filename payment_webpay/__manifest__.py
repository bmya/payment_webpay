# -*- coding: utf-8 -*-

{
    'name': 'Webpay Payment provider',
    'category': 'Accounting',
    'author': 'Daniel Santibáñez Polanco',
    'summary': 'Payment provider: Webpay Implementation',
    'website': 'https://globalresponse.cl',
    'version': "2.0.0",
    'description': """Webpay Payment provider""",
    'depends': [
        'payment',
        'payment_currency',
        'sale'
    ],
    'external_dependencies': {
        'python':[
            'urllib3',
            'transbank-sdk',
        ],
    },
    'data': [
        'views/webpay.xml',
        'views/payment_provider.xml',
        'views/res_config_settings.xml',
        'views/payment_transaction.xml',
        'data/webpay.xml',
    ],
    'installable': True,
    'application': True,
}
