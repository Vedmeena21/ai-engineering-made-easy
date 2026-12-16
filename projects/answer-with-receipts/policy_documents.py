"""
The source documents for the answer-with-receipts demo: invented policies
for a fictional company called Harlow Freight. Sections are numbered
paragraphs; citation always points at a (document, section) pair, with the
quote pointing at the exact sentence inside it.
"""

DOCUMENTS = [
    {
        "doc_id": "remote-work-policy",
        "title": "Remote Work Policy",
        "sections": {
            1: "Employees in grade 3 or above may work from home up to three "
               "days per week. A manager must approve the specific days in "
               "writing before the first remote day.",
            2: "Employees below grade 3 may work from home only with a "
               "written exception from the department head. The exception "
               "expires after ninety days and must be renewed.",
            3: "A remote employee must be reachable on the company chat "
               "system during their stated working hours. Missing three "
               "check-ins in a month triggers a review with the manager.",
        },
    },
    {
        "doc_id": "expense-reimbursement-policy",
        "title": "Expense Reimbursement Policy",
        "sections": {
            1: "Meals during approved travel are reimbursed up to forty "
               "dollars per day. Receipts are required for any single meal "
               "over fifteen dollars.",
            2: "Mileage for a personal car used on company business is "
               "reimbursed at fifty-eight cents per mile. The employee must "
               "log the starting and ending odometer reading.",
            3: "Reimbursement requests must be filed within thirty days of "
               "the expense. A request filed after thirty days is denied "
               "unless the finance director grants a written exception.",
            4: "Alcohol is never reimbursed under this policy, even when it "
               "appears on a receipt with other approved items.",
        },
    },
    {
        "doc_id": "vacation-and-leave-policy",
        "title": "Vacation and Leave Policy",
        "sections": {
            1: "Full-time employees accrue fifteen vacation days per year, "
               "credited at the start of each calendar year. Part-time "
               "employees accrue vacation on a prorated basis.",
            2: "Unused vacation days carry over to the next year up to a "
               "maximum of five days. Any days beyond that maximum are "
               "forfeited on December thirty-first.",
            3: "An employee requesting more than five consecutive vacation "
               "days must submit the request at least fourteen days in "
               "advance.",
        },
    },
    {
        "doc_id": "parental-leave-policy",
        "title": "Parental Leave Policy",
        "sections": {
            1: "A parent who has worked at Harlow Freight for at least "
               "twelve months is eligible for twelve weeks of paid parental "
               "leave after a birth, adoption, or placement of a foster "
               "child.",
            2: "Parental leave must begin within six months of the "
               "qualifying event. It may be taken in one continuous block "
               "or split into two blocks with manager approval.",
            3: "An employee on parental leave keeps their health coverage "
               "at the active-employee rate for the full duration of the "
               "leave.",
        },
    },
    {
        "doc_id": "data-retention-policy",
        "title": "Data Retention Policy",
        "sections": {
            1: "Shipment records are kept for seven years after delivery, "
               "after which they are deleted from every production and "
               "backup system.",
            2: "Customer support chat logs are kept for two years. A "
               "customer may request earlier deletion by emailing the "
               "privacy office.",
            3: "Driver location data collected during a delivery route is "
               "kept for ninety days and is not shared outside the "
               "logistics team.",
            4: "Backups of deleted records are purged within thirty days of "
               "the deletion request, including any offsite backup copy.",
        },
    },
    {
        "doc_id": "security-incident-response-policy",
        "title": "Security Incident Response Policy",
        "sections": {
            1: "Any employee who suspects a security incident must report "
               "it to the security team within one hour of noticing it.",
            2: "The security team must contain a confirmed incident within "
               "four hours of the report and notify affected customers "
               "within seventy-two hours.",
            3: "A lost or stolen company laptop must be reported "
               "immediately so its drive encryption key can be revoked.",
        },
    },
    {
        "doc_id": "equipment-and-device-policy",
        "title": "Equipment and Device Policy",
        "sections": {
            1: "Every employee is issued one laptop and one phone at hire. "
               "A second device requires written approval from the "
               "department head.",
            2: "Equipment must be returned within five business days of the "
               "employee's last day. A device not returned within that "
               "window is billed to the employee at replacement cost.",
            3: "Warehouse scanners are checked out at the start of a shift "
               "and checked back in at the end of the same shift, with no "
               "exceptions for overnight shifts.",
        },
    },
    {
        "doc_id": "travel-and-booking-policy",
        "title": "Travel and Booking Policy",
        "sections": {
            1: "All flights and hotels for company travel must be booked "
               "through the company travel portal, not booked directly with "
               "an airline or hotel.",
            2: "Economy class is standard for any flight under six hours. "
               "A flight of six hours or longer may be booked in premium "
               "economy with manager approval.",
            3: "A hotel booked above the nightly rate cap requires written "
               "approval from the traveler's manager before booking.",
        },
    },
    {
        "doc_id": "vendor-onboarding-policy",
        "title": "Vendor Onboarding Policy",
        "sections": {
            1: "A new vendor must submit a signed data handling agreement "
               "before any shipment or customer data is shared with them.",
            2: "Vendors that will access the warehouse management system "
               "must complete a security review before their account is "
               "created.",
            3: "A vendor contract over fifty thousand dollars per year "
               "requires sign-off from the finance director in addition to "
               "the requesting department.",
        },
    },
    {
        "doc_id": "code-of-conduct",
        "title": "Code of Conduct",
        "sections": {
            1: "Every employee must complete the annual conduct training "
               "within thirty days of its release.",
            2: "An employee who witnesses a conduct violation should report "
               "it to a manager or to the anonymous ethics line, whichever "
               "feels safer to them.",
            3: "Gifts from a vendor or customer worth more than fifty "
               "dollars must be declined or reported to the compliance "
               "office.",
        },
    },
]
