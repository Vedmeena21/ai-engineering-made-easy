// Shipment demo: a type-mismatch bug the TypeScript checker catches before
// any code runs, and the one-line fix.

// Shape of a shipment record. weightKg is declared as a number because
// every downstream calculation (fees, carrier limits) expects an actual
// number, not a string holding digits.
interface Shipment {
  trackingId: string;
  weightKg: number;
}

// Builds the message a carrier gets notified with. Nothing fancy: it just
// reads the two fields off a Shipment.
function notifyCarrier(shipment: Shipment): string {
  return `Carrier notified for ${shipment.trackingId}, ${shipment.weightKg}kg`;
}

// --- BUG -------------------------------------------------------------
// This is the mistake: weightKg holds the text "12" instead of the number
// 12. Easy to do if the value came off a form field. The object is first
// stored in a plain variable with no Shipment annotation, so TypeScript
// infers its own type from the values:
//   { trackingId: string; weightKg: string }
// Assigning that variable where a Shipment is required makes the checker
// compare the two whole types, field by field, and reject the assignment.
// The broken line is commented out because the point of this file is to
// show what the checker says, not to leave a line in that fails to
// typecheck.
//
// const rawInput = { trackingId: "TRK-204", weightKg: "12" };
// const badShipment: Shipment = rawInput;
//
// For this variable-to-variable assignment, the error reads like this:
//
//   error TS2322: Type '{ trackingId: string; weightKg: string; }' is not
//   assignable to type 'Shipment'.
//     Types of property 'weightKg' are incompatible.
//       Type 'string' is not assignable to type 'number'.
//
// Passing the same variable to notifyCarrier(rawInput) is the same kind of
// whole-type comparison, so it fails for the same reason. Its first line
// is TS2345 ("Argument of type ... is not assignable to parameter of type
// ...") and the nested lines about 'weightKg' follow it.
//
// The source being a variable matters. If the object were written inline
// as a fresh literal, for example
//   const badShipment: Shipment = { trackingId: "TRK-204", weightKg: "12" };
// the checker reports the problem at the weightKg property itself, as one
// short message: error TS2322: Type 'string' is not assignable to type
// 'number'. The same applies to a literal written directly inside the
// call to notifyCarrier. The nested three-line form above is what shows
// up when an already-typed value is assigned or passed.

// --- FIX ---------------------------------------------------------------
// Remove the quotes. weightKg is now an actual number, so the inferred
// type of the variable is { trackingId: string; weightKg: number }, which
// matches Shipment, and the checker accepts the assignment.
const checkedInput = { trackingId: "TRK-204", weightKg: 12 };
const goodShipment: Shipment = checkedInput;

const message: string = notifyCarrier(goodShipment);

// Expected to print: Carrier notified for TRK-204, 12kg
console.log(message);
