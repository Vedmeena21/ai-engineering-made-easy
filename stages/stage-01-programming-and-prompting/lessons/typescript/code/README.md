# Shipment demo: a type mismatch TypeScript catches before anything runs

`shipment_demo.ts` is the worked example from the lesson: a `Shipment`
interface and a `notifyCarrier` function, with a deliberate type mismatch
(`weightKg` written as the text `"12"` instead of the number `12`) and the
one-line fix.

## What was and was not checked

The builder of this lesson had no Node.js or `tsc` install, so the file was
written by hand and no `tsc` was run while building it. A later reviewer
checked the error shapes described in the file's comments with `tsc` 5.9.3.
That is the extent of the checking: the file has not been run as a program
here, and no test suite accompanies it because the code is TypeScript and
the lesson ships without one.

## What's in the file

- `Shipment`: an interface with `trackingId: string` and
  `weightKg: number`.
- `notifyCarrier(shipment: Shipment)`: reads both fields and returns a
  message string. Its logic never changes between the buggy and fixed
  versions; only the shape of the data handed to it does.
- The buggy lines are left commented out. The object is first stored in a
  plain variable (`rawInput`, with `weightKg: "12"`) and then assigned to a
  `Shipment`. Because the source is an already-typed variable, the checker
  compares the two whole types and reports a nested error: `TS2322` with
  "Types of property 'weightKg' are incompatible" and "Type 'string' is not
  assignable to type 'number'". Passing `rawInput` straight to
  `notifyCarrier` gives `TS2345` with the same nested lines.
- If the object is written inline as a fresh literal instead, the error is
  one short `TS2322` message at the `weightKg` property.
- The live code at the bottom uses the fixed value (`weightKg: 12`, a
  number), assigns it to a `Shipment`, and calls `notifyCarrier`.

## If you have a TypeScript toolchain

```
npx tsc --noEmit shipment_demo.ts   # typechecks the live (fixed) code
```

Uncommenting the `rawInput` and `badShipment` lines and running `tsc` again
reproduces the nested `TS2322` error described above.
