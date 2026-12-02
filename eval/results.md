# Eval results

## CatalogService.search (reference keyword ranking): 10/20
Failing:
- armoured cable 6mm (got P-0013, want P-0022)
- TORQMAX (got P-0042, want P-0043)
- wd40 (got None, want P-0055)
- elcb (got None, want P-0026)
- hard hat with vents (got P-0016, want P-0049)
- rust loosener can (got P-0061, want P-0055)
- disposable hand protection (got P-0029, want P-0050)
- fluorescent worker jacket (got None, want P-0052)
- spike arrestor for switchboard (got P-0002, want P-0029)
- dynabolt (got None, want P-0007)

## Hybrid, glossary OFF (the number I trust)

### Before (exact_name_bonus = exact_code_bonus = 0.5): 13/20
Failing:
- TORQMAX (got P-0042, want P-0043)
- elcb (got None, want P-0026)
- rust loosener can (got None, want P-0055)
- disposable hand protection (got P-0029, want P-0050)
- fluorescent worker jacket (got None, want P-0052)
- spike arrestor for switchboard (got None, want P-0029)
- dynabolt (got None, want P-0007)
Auto-selected 8/20; wrong auto-selects: 0 

### After  (exact_name_bonus 0.5 -> 0.35): 14/20
Failing:
- elcb (got None, want P-0026)
- rust loosener can (got None, want P-0055)
- disposable hand protection (got P-0029, want P-0050)
- fluorescent worker jacket (got None, want P-0052)
- spike arrestor for switchboard (got None, want P-0029)
- dynabolt (got None, want P-0007)
Auto-selected 8/20; wrong auto-selects: 0 

Fixed by the change: ['TORQMAX']
Broken by the change: none
vs CatalogService: hybrid wins on ['TORQMAX', 'armoured cable 6mm', 'hard hat with vents', 'wd40']; hybrid loses on none

## Hybrid, glossary ON (contaminated: entries written after seeing failures)

### Before (exact_name_bonus = exact_code_bonus = 0.5): 19/20
Failing:
- TORQMAX (got P-0042, want P-0043)
Auto-selected 12/20; wrong auto-selects: 0 

### After  (exact_name_bonus 0.5 -> 0.35): 20/20
Failing: none
Auto-selected 12/20; wrong auto-selects: 0 

Fixed by the change: ['TORQMAX']
Broken by the change: none
vs CatalogService: hybrid wins on ['TORQMAX', 'armoured cable 6mm', 'disposable hand protection', 'dynabolt', 'elcb', 'fluorescent worker jacket', 'hard hat with vents', 'rust loosener can', 'spike arrestor for switchboard', 'wd40']; hybrid loses on none

## Probe set: queries for products we do NOT stock (should never auto-select)
Written by me after reading the data - a sanity check, not a benchmark.

### numeric_veto=False: 4/12 wrongly auto-selected
- safety boots size 9 -> P-0053 (only size 7 exists)
- pvc pipe 50mm -> P-0058 (only 25mm exists)
- gate valve 25mm -> P-0061 (only 50mm exists)
- mcb 63a -> P-0023 (P-0023 and P-0024 look like one product entered twice)

### numeric_veto=True: 1/12 wrongly auto-selected
- mcb 63a -> P-0023 (P-0023 and P-0024 look like one product entered twice)

