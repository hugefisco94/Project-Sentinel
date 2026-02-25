-- Project Sentinel — Supply Chain Seed Data (SQLite compatible)

INSERT OR IGNORE INTO supply_chain_node
  (node_id, node_name, node_type, country_code, parent_org, criticality_score, chokepoint_flag, notes)
VALUES
  ('node_nvidia_hq',         'Nvidia HQ',              'ip_holder',    'US', NULL, 0.30, 0, 'GPU/AI chip designer'),
  ('node_sk_hynix',          'SK Hynix',               'memory_maker', 'KR', NULL, 0.95, 1, 'HBM3E primary producer — global chokepoint'),
  ('node_samsung_semi',      'Samsung Semiconductor',   'memory_maker', 'KR', NULL, 0.90, 1, 'HBM3 secondary producer'),
  ('node_tsmc',              'TSMC',                    'fab',          'TW', NULL, 0.85, 1, 'Advanced node fabrication monopoly'),
  ('node_amkor',             'Amkor Technology',        'packaging',    'KR', NULL, 0.70, 0, 'OSAT advanced packaging'),
  ('node_ase_group',         'ASE Group',               'packaging',    'TW', NULL, 0.65, 0, 'Largest OSAT globally'),
  ('node_packaging_chokepoint_001', 'CoWoS Packaging Hub', 'packaging', 'TW', 'TSMC', 0.92, 1, 'CRITICAL: CoWoS packaging bottleneck'),
  ('node_micron',            'Micron Technology',        'memory_maker', 'US', NULL, 0.50, 0, 'US HBM entrant'),
  ('node_dubai_proxy',       'Dubai Electronics LLC',    'logistics',    'AE', NULL, 0.80, 0, 'Suspected transshipment proxy'),
  ('node_smic',              'SMIC',                     'fab',          'CN', NULL, 0.60, 0, 'BIS Entity List — restricted'),
  ('node_chengdu_inst',      'Chengdu Research Inst',    'end_user',     'CN', 'PLA', 0.95, 0, 'PLA-linked end-user entity'),
  ('node_huawei_semi',       'HiSilicon (Huawei)',       'ip_holder',    'CN', 'Huawei', 0.85, 0, 'Entity List — FDPR restricted');

-- Supply chain dependency edges
INSERT OR IGNORE INTO supply_chain_edge
  (edge_id, from_node_id, to_node_id, dependency_type, dependency_weight)
VALUES
  ('edge_001', 'node_sk_hynix',     'node_nvidia_hq',                   'supplies',       0.95),
  ('edge_002', 'node_samsung_semi', 'node_nvidia_hq',                   'supplies',       0.80),
  ('edge_003', 'node_sk_hynix',     'node_packaging_chokepoint_001',    'packages',       0.90),
  ('edge_004', 'node_tsmc',         'node_packaging_chokepoint_001',    'fabricates_for', 0.95),
  ('edge_005', 'node_sk_hynix',     'node_dubai_proxy',                 'ships_for',      0.40),
  ('edge_006', 'node_dubai_proxy',  'node_chengdu_inst',                'ships_for',      0.70);

-- Known sanctioned entities
INSERT OR IGNORE INTO sanctioned_entity
  (entity_id, entity_name, regime, program, listed_on_utc, url, notes)
VALUES
  ('ent_smic',     'SMIC',                      'US_BIS',  'Entity List',      '2020-12-18T00:00:00Z', 'https://www.bis.doc.gov/index.php/policy-guidance/lists-of-parties-of-concern/entity-list', 'Advanced node restriction'),
  ('ent_huawei',   'Huawei Technologies',        'US_BIS',  'Entity List+FDPR', '2019-05-16T00:00:00Z', 'https://www.bis.doc.gov/index.php/policy-guidance/lists-of-parties-of-concern/entity-list', 'Full FDPR applied'),
  ('ent_chengdu',  'Chengdu Research Institute', 'US_BIS',  'Entity List',      '2023-08-09T00:00:00Z', NULL, 'PLA-linked research entity');
