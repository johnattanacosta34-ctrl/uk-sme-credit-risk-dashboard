-- 002_seed_sectors.sql
-- Loads the sector dimension (1 total + 13 parent sectors + 3 subsectors)
-- Subsectors are inside a parent sector and must not be added to its total.

-- Step 1: total and parent sectors
insert into public.dim_sectors (sector_code, sector_name, sector_level, parent_sector_id) values
  ('TOTAL',                    'All SMEs',                                                    'Total',     null),
  ('AGRICULTURE',              'Agriculture, hunting and fishing',                            'Parent',    null),
  ('MINING',                   'Mining and quarrying',                                        'Parent',    null),
  ('MANUFACTURING',            'Manufacturers',                                               'Parent',    null),
  ('UTILITIES',                'Electricity, gas and water suppliers',                        'Parent',    null),
  ('CONSTRUCTION',             'Construction companies',                                      'Parent',    null),
  ('WHOLESALE_RETAIL',         'Wholesale and retail trade and repair',                       'Parent',    null),
  ('HOTELS_RESTAURANTS',       'Hotels and restaurants',                                      'Parent',    null),
  ('TRANSPORT_COMMUNICATION',  'Transport, storage and communication companies',              'Parent',    null),
  ('REAL_ESTATE_PROF_SERVICES','Real estate, professional services and support activities',  'Parent',    null),
  ('PUBLIC_ADMIN_DEFENCE',     'Public administration and defence',                           'Parent',    null),
  ('EDUCATION',                'Education providers',                                         'Parent',    null),
  ('HEALTH_SOCIAL_WORK',       'Health and social work organisations',                        'Parent',    null),
  ('RECREATIONAL_PERSONAL',    'Recreational, personal and community service organisations', 'Parent',    null);

-- Step 2: subsectors, linked to their parent sector
insert into public.dim_sectors (sector_code, sector_name, sector_level, parent_sector_id) values
  ('DEVELOPMENT_OF_BUILDINGS', 'Development of buildings',
     'Subsector', (select id from public.dim_sectors where sector_code = 'CONSTRUCTION')),
  ('BUY_SELL_RENT_REAL_ESTATE', 'Buying, selling and renting of real estate',
     'Subsector', (select id from public.dim_sectors where sector_code = 'REAL_ESTATE_PROF_SERVICES')),
  ('REAL_ESTATE_FEE_CONTRACT', 'Real estate and related activities on a fee or contract basis',
     'Subsector', (select id from public.dim_sectors where sector_code = 'REAL_ESTATE_PROF_SERVICES'));