# -*- coding: utf-8 -*-
{
    'name': 'LTS Quotations with Claude (AI)',
    'summary': 'Draft quotations from conversation summaries and complete them with supplier offers, with Claude',
    'author': 'latus GmbH',
    'website': 'https://www.latus.ch',
    'version': '20.0.1.4.1',
    'category': 'Sales/Sales',
    'depends': ['sale_management'],
    'external_dependencies': {'python': ['anthropic', 'openpyxl']},
    'data': [
        'security/ir.access.csv',
        'data/lts_quote_ai_rule_data.xml',
        'wizard/lts_quote_ai_wizard_views.xml',
        'views/sale_order_views.xml',
        'views/lts_quote_ai_rule_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'lts_quote_ai/static/src/js/fields/lts_review_icon_field.js',
            'lts_quote_ai/static/src/xml/fields/lts_review_icon_field.xml',
        ],
    },
    'demo': [
        'demo/lts_quote_ai_demo.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'OEEL-1',
}
