# Tool design demo

Standard library only, no network, no API key, no randomness.

The chooser is not a model. It counts words shared between a request and each tool definition, with crude plural folding. The scores show how the harness works, not how a real model would read the wording. To test a real model, pass a function that calls it into `evaluate()`.

Run the tests:

    cd code
    python3 -m unittest -v

Real output (last lines):

```

----------------------------------------------------------------------
Ran 15 tests in 0.001s

OK
```

Run the demo:

    python3 tool_design_demo.py

Real output:

```
The chooser is a word-overlap stand-in, not a model.

=== draft 1
lint:
  get_item: vague name
  get_item.id: no description
  get_item / search: descriptions overlap
  get_item / update: descriptions overlap
  search: vague name
  search.q: no description
  search / update: descriptions overlap
  update: vague name
  update.id: no description
  update.data: no description
  update.data: untyped catch-all
choices (tool, args):
  ok NO  get_item         Find victorian costumes in size 38
  NO NO  None             What medieval things do you have in a 42?
  NO NO  None             Reserve VIC-02 for the show on 2027-03-12
  NO NO  None             Can you hold MED-01 for 2027-04-02?
  NO NO  None             Reserve VIC-02 for me
  NO NO  None             VIC-01 came back and it is clean
  NO NO  None             Record the return of MED-01, it is damaged
  NO NO  None             VIC-02 is back with a torn sleeve
  ok -   None             Refund my two tickets for Saturday
  ok -   None             What time does the show start?
  ok -   None             Who is directing the spring play?
tool selection: 4/11   argument values: 0/8
confused (expected job -> chosen):
  find -> none: 1
  reserve -> none: 3
  return -> none: 3

=== draft 2
lint:
  find_costumes / reserve_costume: descriptions overlap
choices (tool, args):
  ok ok  find_costumes    Find victorian costumes in size 38
  NO NO  None             What medieval things do you have in a 42?
  ok ok  reserve_costume  Reserve VIC-02 for the show on 2027-03-12
  NO NO  None             Can you hold MED-01 for 2027-04-02?
  ok ok  reserve_costume  Reserve VIC-02 for me  [ask for: show_date]
  ok ok  record_return    VIC-01 came back and it is clean
  ok ok  record_return    Record the return of MED-01, it is damaged
  ok NO  record_return    VIC-02 is back with a torn sleeve  [ask for: condition]
  ok -   None             Refund my two tickets for Saturday
  NO -   find_costumes    What time does the show start?  [ask for: era, size]
  ok -   None             Who is directing the spring play?
tool selection: 8/11   argument values: 5/8
confused (expected job -> chosen):
  find -> none: 1
  none -> find_costumes: 1
  reserve -> none: 1

=== an error that says what to do next
reserve VIC-01 -> {'ok': False, 'reason': 'VIC-01 is already booked on that date', 'value': '2027-03-12', 'next_step': 'call find_costumes and pick a free one', 'next_tool': 'find_costumes', 'next_arguments': {'era': 'victorian', 'size': 38, 'show_date': '2027-03-12'}}
find_costumes  -> ['VIC-02']
reserve VIC-02 -> {'ok': True, 'costume_code': 'VIC-02', 'show_date': '2027-03-12'}
same call again -> {'ok': True, 'costume_code': 'VIC-02', 'show_date': '2027-03-12', 'already_done': True}
```

Reading the output: draft 2 scores higher with the same chooser and the same eleven requests, and still fails. "a 42" and "hold" share no words with the right tool, "show" pulls a question about start time to find_costumes (a tie, first listed wins), and "torn sleeve" never says "damaged". The lint also reports that two draft 2 descriptions overlap. Argument values are compared by name over the eight requests that need a tool.

Files: tool_design_demo.py (two drafts, lint, overlap_chooser, evaluate, reserve_costume, scripted_retry) and test_tool_design_demo.py (15 tests).
