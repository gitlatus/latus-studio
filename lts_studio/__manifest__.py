# -*- coding: utf-8 -*-
{
    'name': 'Latus Studio',
    'summary': 'Customer requests for Odoo improvements as project tasks',
    'author': 'latus GmbH',
    'website': 'https://www.latus.ch',
    'version': '20.0.1.0.0',
    'category': 'Services/Project',
    'depends': ['project'],
    'data': [
        'views/project_task_views.xml',
        'views/lts_studio_menus.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'OEEL-1',
}
