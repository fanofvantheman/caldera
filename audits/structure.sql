AUDIT (name hierarchy_every_member_reaches_root);
/* blocking: a member that cannot reach the root is volume or money no total ever sees */
SELECT DISTINCT descendant_code FROM @this_model WHERE NOT reaches_root;

AUDIT (name week_in_one_period);
/* blocking: a week in two periods, or a period with no weeks, breaks every accrual */
SELECT week_id, COUNT(DISTINCT period) AS periods FROM @this_model GROUP BY week_id HAVING COUNT(DISTINCT period) <> 1;

AUDIT (name period_single_open);
/* blocking: exactly one open period, or nothing is current */
SELECT COUNT(*) AS open_periods FROM @this_model WHERE period_state = 'OPEN' HAVING COUNT(*) <> 1;

AUDIT (name version_vocabulary);
SELECT version_id, version_kind, status FROM @this_model
WHERE version_kind NOT IN ('actual', 'business_plan', 'latest_view', 'scenario') OR status NOT IN ('open', 'frozen', 'closed', 'retired');

AUDIT (name version_from_point);
/* blocking: a version's from point is a period at or before the last closed one, and its horizon ends inside what the
   models calculate on it — a grid showing plan periods nothing calculates would show empty months as a plan */
SELECT version_id, from_period, plan_through, horizon_end FROM @this_model
WHERE NOT from_not_after_closed OR NOT horizon_inside_reach OR horizon_periods < 0 OR horizon_quarters < 0;

AUDIT (name material_product_exists);
SELECT material_code FROM @this_model WHERE NOT product_exists;

AUDIT (name material_life_declared);
/* blocking: a finished material whose product declares no useful life — a number of days, 0 or unlimited (ambiguity #384 (c)) */
SELECT material_code, useful_life FROM @this_model WHERE product_exists AND life_days IS NULL AND NOT life_unlimited;

AUDIT (name bom_component_known);
SELECT parent_material, component_material FROM @this_model WHERE NOT component_known;

AUDIT (name ship_to_account_exists);
SELECT ship_to_code FROM @this_model WHERE NOT account_exists;

AUDIT (name ship_to_serving_node_exists);
SELECT ship_to_code, serving_node FROM @this_model WHERE NOT serving_node_exists;

AUDIT (name line_area_exists);
SELECT line_code FROM @this_model WHERE NOT area_exists;

AUDIT (name lane_endpoints_known);
SELECT from_node, to_code FROM @this_model WHERE NOT endpoints_known;

AUDIT (name route_line_exists);
SELECT route_code, line_code FROM @this_model WHERE NOT line_exists;

AUDIT (name route_material_exists);
SELECT route_code, material_code FROM @this_model WHERE NOT material_exists;

AUDIT (name capacity_line_exists);
SELECT line_code, period FROM @this_model WHERE NOT line_exists;

AUDIT (name plant_lane_known);
/* blocking: a lane between the plants whose ends are not two sites of the network (ambiguity #375 (c)) */
SELECT from_plant, to_plant FROM @this_model WHERE NOT ends_known;

AUDIT (name freight_rate_on_a_lane);
/* blocking: a freight rate on a lane between the plants the business has not declared, or below zero (ambiguity #375) */
SELECT from_plant, to_plant, rate_from FROM @this_model WHERE NOT lane_known OR rate_per_pallet < 0;
