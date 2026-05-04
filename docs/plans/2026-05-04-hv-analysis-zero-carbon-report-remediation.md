# hv-analysis Zero-Carbon Report Remediation Checklist

Apply this after the next `hv-analysis` skill round lands. Target report:
`/Users/vamlevord/developer/execution/零碳园区与绿电直连最新政策与实践/零碳园区与绿电直连最新政策与实践_v1.md`

## Report-level fixes

1. Replace the implied generic reader with the actual role:
- Target reader: financial leasing / project diligence practitioner
- Target scenario: policy-heavy, mechanism-heavy project assessment

2. Rewrite `六、启发式追问索引`
- Remove tip-like prompts
- Convert each prompt into a mechanism question with at least 2 of:
  - variable
  - boundary condition
  - cost / benefit redistribution
  - validation action

3. Rebuild `8.1 术语速查`
- Demote `SPV`, `直租`
- Promote:
  - `下网电量`
  - `占用容量`
  - `配电网`
  - `增量配电网`
  - `需求响应`
  - `接网`
  - `调度`
  - `220（330）kV专项评估`

4. Rebuild `8.2 展开解释`
- Use the mechanism skeleton:
  1. it is
  2. how it works in the system
  3. who it constrains
  4. why it affects project judgment
  5. what is commonly misunderstood

5. Rebuild `8.3 延伸阅读材料`
- Remove high overlap with chapter 7
- Add true learning-path materials for:
  - zero-carbon park rules
  - green power direct connection rules
  - local implementation plans
  - grid / dispatch / access rules
  - demand response and storage mechanism materials
  - only then technical papers or arXiv-style supplements where useful

6. Reclassify financial leasing cases
- `主案例`: only if it directly supports zero-carbon park / green power direct connection core mechanism
- `相邻案例`: similar mechanism or similar revenue structure
- `远缘案例`: financing structure inspiration only

7. Add explicit case labels in the report
- Every case used in正文 should state why it is present:
  - proves the core claim
  - explains an adjacent mechanism
  - offers structure inspiration only

8. Expand the mechanism-heavy passages around:
- fee bearing under grid-connected vs off-grid projects
- down-grid power vs occupied capacity
- why incremental distribution grids matter
- what demand response means here
- whether storage can face the market
- what dispatch and grid access mean in this project class

## Acceptance for the remediated report

- Chapter 6 no longer reads like tips
- `8.3` no longer reads like `7` reordered
- term priority matches the actual reader role
- case relevance is explicit and layered
- the user's listed mechanism questions are at least mostly answerable from the report and appendix without a second AI conversation
