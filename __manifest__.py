# -*- coding: utf-8 -*-
{
    'name': "Automatic Currency Update",

    'summary': """
        Este módulo permite mantener un historial de los precios de los productos,
        """,

    'description': """
        Este módulo permite mantener un historial de los precios de los productos,
        y actualizar automáticamente el precio de los productos en base a la moneda del país.
    """,

    'author': "GonzaOdoo",
    'website': "http://www.yourcompany.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/master/odoo/addons/base/module/module_data.xml
    # for the full list
    'category': 'Uncategorized',
    'version': '1.0',

    # any module necessary for this one to work correctly
    'depends': ['account','sale','base'],

    # always loaded
    "data": ["views/res_currency.xml",
             "views/cron_update.xml",
            ],
}
