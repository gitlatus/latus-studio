# -*- coding: utf-8 -*-
{
    'name': 'LTS Quote from Supplier Offers (AI)',
    'summary': 'Draft quotation lines from supplier offers (PDF, Excel, images) with Claude',
    'author': 'latus GmbH',
    'website': 'https://www.latus.ch',
    'version': '20.0.1.0.0',
    'category': 'Sales/Sales',
    'depends': ['sale_management'],
    'external_dependencies': {'python': ['anthropic', 'openpyxl']},
    'data': [
        'security/ir.access.csv',
        'wizard/lts_quote_ai_wizard_views.xml',
        'views/sale_order_views.xml',
    ],
    'demo': [
        'demo/lts_quote_ai_demo.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'OEEL-1',
}
