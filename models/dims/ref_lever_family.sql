/* The kinds of lever a planner has (ambiguity #439 (a); the planning model's capacities.md §Levers, CH 2026-11-06): for a plan
   short of or over anything — a material, hours on a line, space, cash — the same few in any business, and accept, the baseline
   every other is measured against. The planning model's, not the business's (#427): a business does not set them. Each says
   what it is and gives examples of kinds, naming nothing of any business. Each response the build has names its family
   (dims.ref_response.family); a family no response names is pulled by nothing here. The standing instructions a model is sent
   read their list from here (face/agent_ops.py). */
MODEL (name dims.ref_lever_family, kind FULL, grain (family));
SELECT * FROM (VALUES
  ('step_tier',      'Step it up',                 'more of the same at its next step - spot or contract tonnes at their price, overtime or another shift, overflow space, a spot carrier', 1),
  ('recipe_route',   'Change the recipe or the route', 'another bill, another line, another plant', 2),
  ('buy_conversion', 'Buy the conversion',         'have it made by someone else', 3),
  ('move_time',      'Move the time',              'make or buy ahead, into periods with slack - it costs storage, shelf life and cash', 4),
  ('move_demand',    'Move the demand',            'shape it, or allocate what there is', 5),
  ('accept',         'Accept',                     'leave it as it is - always on the list, and the baseline every other lever is measured against', 6)
) AS t (family, family_name, says, ord)
