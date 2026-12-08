# -*- coding: utf-8 -*-
{
    'name': 'Latus Studio',
    'summary': 'Customer requests for Odoo improvements as project tasks, with a portal card',
    'author': 'latus GmbH',
    'website': 'https://www.latus.ch',
    'version': '20.0.1.10.0',
    'category': 'Services/Project',
    'depends': ['project'],
    'data': [
        'security/lts_studio_security.xml',
        'security/ir.access.csv',
        'data/ir_cron_data.xml',
        'data/portal_entry_data.xml',
        'wizard/lts_studio_handover_views.xml',
        'views/project_task_views.xml',
        'views/res_partner_views.xml',
        'views/portal_templates.xml',
        'views/lts_studio_menus.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'OEEL-1',
}
