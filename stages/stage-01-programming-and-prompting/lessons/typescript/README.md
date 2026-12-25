# TypeScript

This lesson is self-contained. It assumes you have seen a little code in some language, and nothing about TypeScript or JavaScript in particular.

## The idea in a paragraph

TypeScript is JavaScript with a type checker placed in front of it. Almost any valid JavaScript file is already close to valid TypeScript. What changes is that before the code runs, a separate pass reads how values are declared and used and reports places where they do not line up: a function that expects a number being handed text, or an object missing a field that other code assumes is there. Separately, TypeScript is compiled into plain JavaScript, and the types are removed in that step, so none of them exist while the program runs. Checking and emitting are different steps: by default the JavaScript is still produced even when the checker reports errors. The type system is a safety net for the person writing the code, not a feature of the running program. Its value is catching mismatched or missing data at the line where the mistake was made, instead of at the moment a user hits it.

The reason this matters for AI engineering is practical. Agent and tool-calling code passes structured data constantly, and a large share of the code you will meet in that area is written in TypeScript. Being able to read it at a glance, and write a little of it, is the goal here. This is not a language course: classes, advanced generics, modules and build tooling are left out.

## How it works

### Why a checker helps

JavaScript lets any value flow into any slot. A function can be called with the wrong number or kind of arguments and JavaScript will often still run. Sometimes the result is `undefined`, sometimes a confusing error several calls later, far from the real mistake. The checker looks at the declared shapes across the whole program and flags that kind of mismatch immediately, with a specific message, at the line responsible.

The checking happens before running, which is why it is described as a development-time tool. Think of it as a very thorough reviewer who reads every call and asks whether the thing passed in matches the thing the function said it needs.

### Inference and basic types

You do not have to write a type on everything. When a variable is given a value directly, TypeScript looks at that value and decides the type itself. Assign the text `"hello"` with `let` and the variable is treated as a `string` from then on (with `const` the type is the narrower literal `"hello"`, since it can never change). This inference covers most everyday code. Explicit annotations are needed where the checker has nothing to look at, such as a function parameter, which has no incoming value yet, or where you want a type wider than the first value suggests.

The basic types are the familiar JavaScript ones: `string`, `number`, `boolean` and a few others. TypeScript adds a handful of its own:

- `any` switches checking off for a value entirely.
- `unknown` holds a value without saying what it is, and forces a check before the value is used for anything specific. The usual check is narrowing: `if (typeof x === "string") { ... }` tells the checker that inside the braces `x` is a `string`, so string operations are allowed there and nowhere else.
- `void` describes a function that returns nothing useful.
- `never` marks a place that should be unreachable.

These exist because plain JavaScript has no way to say "I do not yet know the shape of this" or "this cannot happen". Being able to state those precisely is better than ignoring them.

### Describing the shape of data

Real programs mostly pass around structured data, objects with named fields, more than lone strings or numbers. An `interface` gives such a structure a name:

```ts
interface Order {
  id: string;
  total: number;
  isPaid: boolean;
}
```

Wherever an `Order` is expected, TypeScript checks that the value handed over has those fields with those types. It does this by shape, not by name. An object with an `id`, a `total` and an `isPaid` of the right types counts as an `Order` even if nothing ever labelled it one. This is called structural typing. Extra fields on a value that already exists in a variable do not cause a problem, but a fresh object literal written directly where an `Order` is expected is also checked for unknown fields, and an extra one is rejected as a likely typo. It matters for API data in particular, because a response parsed from JSON never arrives labelled with a type. It is just an object, so shape matching is what lets you write down the shape you expect and have incoming data held to it.

A `type` alias can also name a union, a value limited to a few options, such as `let delivery: "pending" | "done"`, which accepts only those two strings. A `type` alias written as an object shape does nearly the same job. The difference that matters at this level is that an interface can be declared again later with more fields and the declarations merge, while a type alias is fixed once written and cannot be reopened and extended by redeclaring it; it is combined with other types using `&` or `|`. A common habit is to prefer `interface` for object shapes and use `type` when a feature only it has is needed, such as naming a union.

### Optional and readonly properties

Not every field is always present, and not every field should be changeable. A `?` after a property name makes it optional: the value may or may not include it, and TypeScript requires a check that it is really there before you use it. The `readonly` modifier marks a property that can be read but not reassigned once the object exists.

```ts
interface Order {
  readonly id: string;
  total: number;
  isPaid: boolean;
  courierNote?: string;
}
```

Here `id` can be read anywhere but never reassigned, and `courierNote` might be missing, so code that reads it has to cope with that. The examples about missing values in this lesson assume TypeScript's strict mode (`strictNullChecks`) is on, which is the default for new projects created with `tsc --init`; with it off, `null` and `undefined` slip through many checks. Neither modifier does anything while the program runs. Both are instructions to the checker and are removed with every other type. `readonly` also does not freeze anything deeply: if a readonly field holds an object, the contents of that object can still be changed.

### Async and await, with types

Work that does not finish immediately, such as a network call, is represented in JavaScript by a `Promise`, a placeholder for a value that will arrive later. `async` and `await` are syntax for working with promises in a way that reads from top to bottom like ordinary code, without nested callbacks. Marking a function `async` makes it always return a promise. Inside it, `await` pauses that function, without blocking anything else, until the promise settles, then hands back the resolved value directly.

TypeScript's contribution is the typing. A promise is written `Promise<T>`, where `T` is the type of the value it will eventually produce.

```ts
async function getOrder(id: string): Promise<Order> {
  const response = await fetch(`/orders/${id}`);
  const data: Order = await response.json();
  return data;
}
```

`getOrder` is declared to return `Promise<Order>`. Anything that calls it and awaits the result gets a value TypeScript already knows is shaped like an `Order`, and can check every later use against that shape. Note the line that reads the response: the annotation `Order` there is a claim, not an inspection. More on that below.

### Why agent and tool code leans on TypeScript

Many AI SDKs and agent frameworks are written in TypeScript or ship a TypeScript version. The reason is the kind of data they move. A tool's input arguments, a tool's return value and the message one agent hands to another are all structured data, and almost all of it crosses a boundary where nothing enforces its shape while the program runs except agreement between the people who wrote each side. That boundary might be a network call, a tool invocation, or a hand-off between agents written separately.

Typing those boundaries as interfaces means a mismatch is flagged by the checker while the code is being written. A tool given the wrong argument shape, or an agent passed a response it does not expect, shows up as an error in the editor and not as a runtime failure after several components are wired together. This becomes more useful as a system grows. More components means more boundaries, and more places for a shape to drift without anyone noticing. A typed contract keeps that drift visible.

The same habit shows up in general TypeScript advice: let types be inferred inside a function, but write them out explicitly on what the code exposes to other code. The inside is yours to change. The edges are where other people's code depends on you.

## A small version in code

To run TypeScript, a real project installs the `typescript` package, runs `tsc` to compile `.ts` files to `.js` (configured by a `tsconfig.json`), then runs the `.js` with node. For quick scripts, node 22.6 or later can run a `.ts` file directly with the `--experimental-strip-types` flag, removing the types without checking them (newer releases enable this by default).

The example is a shipment-notification function. The code is in the `code/` folder as `shipment_demo.ts`.

The error text below reflects how TypeScript reports this specific case: a fresh property-level mismatch for a literal, and the nested form shown for a variable whose own type was already inferred. Exact wording can still vary by compiler version.

First, the data shape and the function that uses it:

```ts
interface Shipment {
  trackingId: string;
  weightKg: number;
}

// Builds the message a carrier gets notified with. Nothing fancy: it just
// reads the two fields off a Shipment.
function notifyCarrier(shipment: Shipment): string {
  return `Carrier notified for ${shipment.trackingId}, ${shipment.weightKg}kg`;
}
```

`weightKg` is declared as a `number` because anything downstream that works out fees or checks carrier limits needs a real number, not a string that happens to contain digits.

Now the mistake. Suppose the weight came off a form field and ends up as the text `"12"`. In the file the object is first stored in a plain variable with no `Shipment` annotation, so TypeScript works out the variable's type from its values, which is `{ trackingId: string; weightKg: string }`. That variable is then assigned where a `Shipment` is required. Both lines are commented out in the file so that the file itself stays valid:

```ts
// const rawInput = { trackingId: "TRK-204", weightKg: "12" };
// const badShipment: Shipment = rawInput;
```

Uncommented, the checker compares the two whole types field by field and rejects the assignment. For this variable-to-variable case the error has this shape:

```text
//   error TS2322: Type '{ trackingId: string; weightKg: string; }' is not
//   assignable to type 'Shipment'.
//     Types of property 'weightKg' are incompatible.
//       Type 'string' is not assignable to type 'number'.
```

Read it from the bottom. The innermost line states the actual problem: text where a number is required. The line above it names the property. The top line names the whole type that was supplied and the type it was supposed to match. `TS2322` is the code TypeScript gives to this class of mismatch, a value of one type placed where another is required.

The source being a variable matters. Written inline as a fresh literal, for example `const badShipment: Shipment = { trackingId: "TRK-204", weightKg: "12" };`, the same mistake is reported at the `weightKg` property itself as one short message, `Type 'string' is not assignable to type 'number'`, without the nested lines. The nested three-line form belongs to the case where an already-typed value is assigned or passed.

Passing `rawInput` to `notifyCarrier(rawInput)` fails for the same reason, with a first line beginning `TS2345` ("Argument of type ... is not assignable to parameter of type ..."). Only that general shape is stated here.

Nothing about `notifyCarrier` is wrong. The checker found a field of the wrong type before any of the function ran. The fix is to remove the quotes:

```ts
const checkedInput = { trackingId: "TRK-204", weightKg: 12 };
const goodShipment: Shipment = checkedInput;

const message: string = notifyCarrier(goodShipment);

// Expected to print: Carrier notified for TRK-204, 12kg
console.log(message);
```

With the quotes gone, `weightKg` is a real number, the inferred type of `checkedInput` is `{ trackingId: string; weightKg: number }`, which matches `Shipment`, and the assignment is accepted.

To check the error text yourself with Node and TypeScript installed, run `npx tsc --noEmit shipment_demo.ts` in the `code/` folder. The live code should type-check without errors. Uncomment the two `rawInput` and `badShipment` lines and run it again, then compare what you get with the shape above. Wording can differ between TypeScript versions, so match on meaning.

## Where it goes wrong

- **Overusing `any`.** `any` does not mean "could be anything, safely". It means "do not check this". Reaching for it every time a type is awkward to write removes the protection TypeScript exists to provide, often on data that most needs checking, such as a parsed API response. `unknown` is the safer form of the same impulse: it accepts anything too, but requires a check before the value is used for anything specific.
- **Treating a type assertion as a guarantee.** Writing `value as SomeType` tells the checker to trust you that the value has that shape. It does not verify anything. If the value does not match at runtime, there is no warning and no protection, and the mismatch turns up later as an ordinary bug, which is exactly what the type system was meant to prevent. An assertion is a promise to the compiler, not a check.
- **Assuming types do something at runtime.** Annotations vanish when TypeScript becomes JavaScript, so they cannot validate data arriving from outside the program: a network response, user input, a file. In `getOrder` above, the response is typed as `Order` because the code says so. Nothing inspects what actually came back, and nothing stops the real response from having a different shape. Types vanish at runtime, so data from outside, such as an API response or the arguments of a tool call, needs an actual runtime check before you trust its type, not just an annotation.
- **Confusing optional with nullable.** A property marked `field?` can be absent altogether. That is different from a property that is always present but may hold `null`. Code that only tests for `undefined` can still break on an explicit `null`, and the reverse.
- **Expecting `readonly` to freeze an object.** It only blocks reassignment of that property through the checker. It does nothing at runtime, and an object held in a readonly field can still be changed from the inside.
- **Treating the error text as universal.** The nested three-line form fits a variable assigned to a typed target. A fresh literal gets a shorter property-level message, and wording varies by version. If your machine's output differs, believe your machine.

## Check yourself

1. Does a TypeScript type annotation exist while the compiled program is running?
2. If a variable holds an object with every field an interface requires, plus an extra one, and was never declared with that interface's name, can it be passed where the interface is expected?
3. What is the difference between marking a property optional (`field?`) and marking it `readonly`?
4. What does `Promise<Order>` as a function's return type tell you?
5. Why is reaching for `any` whenever a type is annoying to write a bad habit?
6. Does writing `value as SomeType` make TypeScript verify that `value` really is `SomeType`?
7. Why does typing the shape of data passed between a tool and an agent matter more as a system gets bigger?
8. Does `readonly` on an interface property stop the underlying object from being changed at runtime?
9. In the shipment example, when `rawInput` is assigned to a `Shipment` variable, which line of the nested error tells you what the actual problem is, and why would the same mistake written as a fresh inline literal produce a shorter message?

<details>
<summary>Answers</summary>

1. No. Types are checked separately and erased when compiling, so the JavaScript that runs has no type information.
2. Yes. TypeScript matches by shape (structural typing), not by name, and the extra field is fine because the value comes from a variable. Written as a fresh object literal at the call, the extra field would be rejected.
3. Optional means the property may be absent and must be checked for before use. `readonly` means it is always present but cannot be reassigned after the object is created. They solve different problems and can be combined.
4. The function is asynchronous and will eventually resolve to a value shaped like `Order`. Awaiting a call to it gives you that `Order`-shaped value directly.
5. `any` turns checking off for that value entirely, which removes the protection TypeScript is there for, often on data like API responses that most needs checking.
6. No. An assertion tells the checker to trust the claim without verifying it. A mismatch is not caught until it causes a problem at runtime.
7. Each added component adds another boundary where a shape could silently drift. A typed contract at that boundary turns a silent mismatch into a checker error while the code is being written.
8. No. It is compile-time only, it blocks reassignment through the checker, and if the field holds an object, that object's contents can still be changed.
9. The innermost line, `Type 'string' is not assignable to type 'number'`, under the line about property `weightKg`. The function was fine; the variable's inferred type had `weightKg` as text where `Shipment` requires a number. The nested chain appears because two whole types are being compared; for a fresh literal the checker points straight at the `weightKg` property and reports only the short message.

</details>
