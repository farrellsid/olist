window.PANEL_QUERIES = [
  {
    "id": "damage_curve",
    "title": "Card 1: average review score and 1-star share by days late",
    "sql": "SELECT\n  GREATEST(LEAST(days_late, 20), -30) AS d,\n  COUNT(*) AS n,\n  AVG(review_score) AS mean_score,\n  AVG(CASE WHEN review_score = 1 THEN 1.0 ELSE 0.0 END) AS one_star_share\nFROM orders\nWHERE days_late BETWEEN -10 AND 14\nGROUP BY 1\nORDER BY 1",
    "expected": [
      [
        -10,
        4618,
        4.332178432221741,
        0.056734517106972714
      ],
      [
        -9,
        4606,
        4.291793313069909,
        0.06643508467216674
      ],
      [
        -8,
        4800,
        4.255625,
        0.07104166666666667
      ],
      [
        -7,
        4815,
        4.25607476635514,
        0.06687435098650052
      ],
      [
        -6,
        3603,
        4.24646128226478,
        0.05967249514293644
      ],
      [
        -5,
        2208,
        4.194746376811594,
        0.0769927536231884
      ],
      [
        -4,
        1903,
        4.1460851287440885,
        0.07251707829742512
      ],
      [
        -3,
        1715,
        4.121865889212828,
        0.080466472303207
      ],
      [
        -2,
        1540,
        4.123376623376624,
        0.08311688311688312
      ],
      [
        -1,
        1450,
        4.1579310344827585,
        0.07448275862068965
      ],
      [
        0,
        1280,
        4.03359375,
        0.08515625
      ],
      [
        1,
        820,
        3.731707317073171,
        0.13048780487804879
      ],
      [
        2,
        536,
        3.1791044776119404,
        0.27425373134328357
      ],
      [
        3,
        496,
        2.683467741935484,
        0.4254032258064516
      ],
      [
        4,
        436,
        2.4977064220183487,
        0.481651376146789
      ],
      [
        5,
        434,
        2.1889400921658986,
        0.5529953917050692
      ],
      [
        6,
        407,
        1.8108108108108107,
        0.6855036855036855
      ],
      [
        7,
        471,
        1.910828025477707,
        0.6263269639065817
      ],
      [
        8,
        330,
        1.709090909090909,
        0.6878787878787879
      ],
      [
        9,
        219,
        1.6666666666666667,
        0.7214611872146118
      ],
      [
        10,
        207,
        1.5797101449275361,
        0.7246376811594203
      ],
      [
        11,
        177,
        1.728813559322034,
        0.7062146892655368
      ],
      [
        12,
        155,
        1.664516129032258,
        0.6903225806451613
      ],
      [
        13,
        189,
        1.7301587301587302,
        0.6825396825396826
      ],
      [
        14,
        169,
        1.5917159763313609,
        0.7396449704142012
      ]
    ]
  },
  {
    "id": "before_arrival",
    "title": "Card 2: share of late-order reviews answered before the parcel arrived",
    "sql": "SELECT\n  COUNT(*) AS n_late_orders,\n  AVG(CASE WHEN answered_before_arrival THEN 1.0 ELSE 0.0 END) AS before_arrival_share\nFROM orders\nWHERE days_late >= 1",
    "expected": [
      [
        6381,
        0.7009873060648801
      ]
    ]
  },
  {
    "id": "carrier_share",
    "title": "Card 2: carrier-side share of late orders, strict / default / lenient",
    "sql": "SELECT\n  COUNT(*) FILTER (WHERE fault_default IS NOT NULL) AS n_late_with_handover,\n  AVG(CASE WHEN fault_strict = 'carrier' THEN 1.0 ELSE 0.0 END)\n    FILTER (WHERE fault_strict IS NOT NULL) AS carrier_share_strict,\n  AVG(CASE WHEN fault_default = 'carrier' THEN 1.0 ELSE 0.0 END)\n    FILTER (WHERE fault_default IS NOT NULL) AS carrier_share_default,\n  AVG(CASE WHEN fault_lenient = 'carrier' THEN 1.0 ELSE 0.0 END)\n    FILTER (WHERE fault_lenient IS NOT NULL) AS carrier_share_lenient\nFROM orders",
    "expected": [
      [
        6380,
        0.6184952978056426,
        0.7230407523510972,
        0.7989028213166144
      ]
    ]
  },
  {
    "id": "seller_crossings",
    "title": "Card 2: sellers below 4.0 stars, raw vs adjusted for carrier-side late orders",
    "sql": "WITH seller_agg AS (\n  SELECT\n    seller_key,\n    COUNT(*) AS n,\n    AVG(review_score) AS raw_mean,\n    AVG(review_score) FILTER (WHERE fault_default IS DISTINCT FROM 'carrier') AS adj_default\n  FROM orders\n  WHERE seller_key IS NOT NULL\n  GROUP BY seller_key\n  HAVING COUNT(*) >= 30\n)\nSELECT\n  COUNT(*) FILTER (WHERE raw_mean < 4.0) AS sellers_below_4_0,\n  COUNT(*) FILTER (WHERE raw_mean < 4.0 AND adj_default >= 4.0) AS sellers_crossing_4_0\nFROM seller_agg",
    "expected": [
      [
        121,
        48
      ]
    ]
  },
  {
    "id": "padding_k1_sp",
    "title": "Card 3: padding SP's promise by 1 day",
    "sql": "WITH curve AS (\n  SELECT\n    GREATEST(LEAST(days_late, 20), -30) AS d,\n    AVG(review_score) AS mean_score\n  FROM orders\n  GROUP BY 1\n),\npadded AS (\n  SELECT\n    GREATEST(LEAST(days_late - 1, 20), -30) AS d,\n    CASE WHEN days_late - 1 >= 1 THEN 1.0 ELSE 0.0 END AS late,\n    GREATEST(days_late - 1, 0) AS extra_days_late\n  FROM orders\n  WHERE customer_state = 'SP'\n)\nSELECT\n  COUNT(*) AS n,\n  AVG(c.mean_score) AS mean_pred_score_k1,\n  AVG(p.late) AS late_share_k1,\n  AVG(p.extra_days_late) AS exp_days_late_k1\nFROM padded p\nJOIN curve c ON c.d = p.d",
    "expected": [
      [
        40266,
        4.222724115190558,
        0.03685491481647047,
        0.3244672925048428
      ]
    ]
  }
];
