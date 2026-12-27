# Where lateness hurts most: slope by state, category, distance band

Descriptive of this data. Numbers: `results/hetero.json`, built by
`python -m olist.hetero build` from `slope_inputs` (contract D3 via `analysis_orders`,
95,824 orders). Method for the kink column: contract D11, same estimator
as `olist.kink`.

**This is a descriptive map of where the slope is steeper or flatter across states, categories and distance bands, not a battery of hypothesis tests: no correction for the number of groups compared is attempted or implied, and no single group's interval should be read as 'significant' on its own.**

Groups with fewer than 200 late orders are listed by name only
("too few late orders"): a slope or a kink fitted on a few dozen late orders is noise,
not a finding, so none is reported.

The honest-CI bound M is computed once on the whole sample (M = 0.04831),
not re-fitted per group, so every group's kink column rests on the same curvature bound
and the columns are directly comparable to each other.

## By customer state

| group | n | n late | OLS slope days 1-7 | OLS slope days -10-0 | kink h=5 | honest 95% CI |
|---|---:|---:|---:|---:|---:|:--|
| AC | 80 | 3 | too few late orders | | | |
| AL | 394 | 82 | too few late orders | | | |
| AM | 144 | 4 | too few late orders | | | |
| AP | 66 | 2 | too few late orders | | | |
| BA | 3,229 | 384 | -0.3014 | -0.0291 | -0.4931 | [-0.8979, -0.0884] |
| CE | 1,273 | 174 | too few late orders | | | |
| DF | 2,070 | 118 | too few late orders | | | |
| ES | 1,969 | 205 | -0.2933 | -0.0343 | -0.4241 | [-0.8944, 0.0461] |
| GO | 1,946 | 124 | too few late orders | | | |
| MA | 712 | 122 | too few late orders | | | |
| MG | 11,285 | 505 | -0.3653 | -0.0346 | -0.4816 | [-0.8379, -0.1253] |
| MS | 699 | 68 | too few late orders | | | |
| MT | 879 | 51 | too few late orders | | | |
| PA | 933 | 100 | too few late orders | | | |
| PB | 512 | 52 | too few late orders | | | |
| PE | 1,579 | 149 | too few late orders | | | |
| PI | 471 | 65 | too few late orders | | | |
| PR | 4,900 | 194 | too few late orders | | | |
| RJ | 12,211 | 1,456 | -0.2977 | -0.0302 | -0.4165 | [-0.7516, -0.0814] |
| RN | 471 | 43 | too few late orders | | | |
| RO | 242 | 7 | too few late orders | | | |
| RR | 41 | 5 | too few late orders | | | |
| RS | 5,326 | 321 | -0.3228 | -0.0219 | -0.3760 | [-0.8112, 0.0592] |
| SC | 3,519 | 284 | -0.2571 | -0.0359 | -0.3450 | [-0.7484, 0.0583] |
| SE | 334 | 50 | too few late orders | | | |
| SP | 40,266 | 1,786 | -0.3385 | -0.0195 | -0.4175 | [-0.7048, -0.1303] |
| TO | 273 | 27 | too few late orders | | | |

## By main category

| group | n | n late | OLS slope days 1-7 | OLS slope days -10-0 | kink h=5 | honest 95% CI |
|---|---:|---:|---:|---:|---:|:--|
| agro_industry_and_commerce | 177 | 7 | too few late orders | | | |
| air_conditioning | 241 | 9 | too few late orders | | | |
| art | 191 | 12 | too few late orders | | | |
| arts_and_craftmanship | 22 | 1 | too few late orders | | | |
| audio | 341 | 40 | too few late orders | | | |
| auto | 3,774 | 273 | -0.4101 | -0.0165 | -0.6047 | [-1.0218, -0.1876] |
| baby | 2,739 | 218 | -0.2187 | -0.0117 | -0.2924 | [-0.7844, 0.1997] |
| bed_bath_table | 9,090 | 666 | -0.2971 | -0.0184 | -0.4420 | [-0.8027, -0.0814] |
| books_general_interest | 488 | 31 | too few late orders | | | |
| books_imported | 50 | 2 | too few late orders | | | |
| books_technical | 253 | 21 | too few late orders | | | |
| cds_dvds_musicals | 12 | 0 | too few late orders | | | |
| christmas_supplies | 122 | 9 | too few late orders | | | |
| cine_photo | 62 | 4 | too few late orders | | | |
| computers | 174 | 8 | too few late orders | | | |
| computers_accessories | 6,480 | 407 | -0.3631 | -0.0355 | -0.2983 | [-0.6909, 0.0943] |
| consoles_games | 1,004 | 59 | too few late orders | | | |
| construction_tools_construction | 719 | 52 | too few late orders | | | |
| construction_tools_lights | 227 | 15 | too few late orders | | | |
| construction_tools_safety | 153 | 4 | too few late orders | | | |
| cool_stuff | 3,502 | 204 | -0.2932 | -0.0322 | -0.4983 | [-0.9422, -0.0544] |
| costruction_tools_garden | 186 | 10 | too few late orders | | | |
| costruction_tools_tools | 94 | 5 | too few late orders | | | |
| diapers_and_hygiene | 25 | 0 | too few late orders | | | |
| drinks | 282 | 15 | too few late orders | | | |
| dvds_blu_ray | 55 | 4 | too few late orders | | | |
| electronics | 2,483 | 190 | too few late orders | | | |
| fashio_female_clothing | 35 | 2 | too few late orders | | | |
| fashion_bags_accessories | 1,803 | 100 | too few late orders | | | |
| fashion_childrens_clothes | 7 | 0 | too few late orders | | | |
| fashion_male_clothing | 105 | 4 | too few late orders | | | |
| fashion_shoes | 229 | 10 | too few late orders | | | |
| fashion_sport | 25 | 1 | too few late orders | | | |
| fashion_underwear_beach | 116 | 11 | too few late orders | | | |
| fixed_telephony | 209 | 9 | too few late orders | | | |
| flowers | 28 | 1 | too few late orders | | | |
| food | 432 | 30 | too few late orders | | | |
| food_drink | 219 | 8 | too few late orders | | | |
| furniture_bedroom | 90 | 6 | too few late orders | | | |
| furniture_decor | 6,142 | 439 | -0.2836 | -0.0289 | -0.3606 | [-0.7449, 0.0236] |
| furniture_living_room | 404 | 29 | too few late orders | | | |
| furniture_mattress_and_upholstery | 37 | 5 | too few late orders | | | |
| garden_tools | 3,381 | 221 | -0.4014 | -0.0332 | -0.6525 | [-1.0839, -0.2211] |
| health_beauty | 8,567 | 633 | -0.3518 | -0.0201 | -0.4104 | [-0.7563, -0.0646] |
| home_appliances | 744 | 33 | too few late orders | | | |
| home_appliances_2 | 226 | 14 | too few late orders | | | |
| home_comfort_2 | 21 | 3 | too few late orders | | | |
| home_confort | 368 | 35 | too few late orders | | | |
| home_construction | 470 | 29 | too few late orders | | | |
| housewares | 5,646 | 300 | -0.3514 | -0.0047 | -0.3879 | [-0.8012, 0.0253] |
| industry_commerce_and_business | 227 | 15 | too few late orders | | | |
| kitchen_dining_laundry_garden_furniture | 235 | 11 | too few late orders | | | |
| la_cuisine | 12 | 0 | too few late orders | | | |
| luggage_accessories | 1,008 | 42 | too few late orders | | | |
| market_place | 266 | 11 | too few late orders | | | |
| music | 36 | 2 | too few late orders | | | |
| musical_instruments | 602 | 46 | too few late orders | | | |
| office_furniture | 1,241 | 99 | too few late orders | | | |
| party_supplies | 37 | 0 | too few late orders | | | |
| perfumery | 3,059 | 200 | -0.3064 | -0.0084 | -0.5194 | [-1.0024, -0.0365] |
| pet_shop | 1,674 | 83 | too few late orders | | | |
| security_and_services | 2 | 0 | too few late orders | | | |
| signaling_and_security | 136 | 5 | too few late orders | | | |
| small_appliances | 601 | 28 | too few late orders | | | |
| small_appliances_home_oven_and_coffee | 72 | 4 | too few late orders | | | |
| sports_leisure | 7,448 | 486 | -0.3175 | -0.0232 | -0.5368 | [-0.9339, -0.1397] |
| stationery | 2,231 | 146 | too few late orders | | | |
| tablets_printing_image | 76 | 3 | too few late orders | | | |
| telephony | 4,049 | 287 | -0.3296 | -0.0430 | -0.4101 | [-0.8185, -0.0017] |
| toys | 3,757 | 232 | -0.1805 | -0.0493 | -0.3441 | [-0.8311, 0.1428] |
| watches_gifts | 5,436 | 395 | -0.3803 | -0.0183 | -0.3570 | [-0.7553, 0.0414] |
| (unknown) | 1,369 | 97 | too few late orders | | | |

## By distance band

| group | n | n late | OLS slope days 1-7 | OLS slope days -10-0 | kink h=5 | honest 95% CI |
|---|---:|---:|---:|---:|---:|:--|
| 300-800 | 39,954 | 2,772 | -0.2976 | -0.0343 | -0.3942 | [-0.6820, -0.1064] |
| 800-1500 | 14,850 | 1,102 | -0.3354 | -0.0313 | -0.4840 | [-0.8091, -0.1589] |
| <300 | 30,661 | 1,459 | -0.3686 | -0.0159 | -0.4581 | [-0.7497, -0.1665] |
| >=1500 | 8,628 | 991 | -0.2721 | -0.0300 | -0.2881 | [-0.6293, 0.0530] |
| (unknown) | 1,731 | 57 | too few late orders | | | |

## Limits

No multiple-comparison correction is attempted or implied: this is a map to be read as a
whole, not a set of independent significance tests, and a single group's interval should
not be read as "significant" in isolation.

