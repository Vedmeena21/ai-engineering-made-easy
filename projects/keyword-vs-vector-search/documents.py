"""
Document collection for the keyword-vs-vector search demo.

Every document below is invented for this demo. The company, product
codes, policies and FAQ answers do not describe a real business.
"""

DOCUMENTS = [
    {
        "id": 1,
        "title": "SB-200 Blender quick start guide",
        "text": (
            "The SB-200 blender has three speed settings and a pulse button. "
            "Fill the jug below the max line, lock the lid, then press start. "
            "Always attach the blade base before adding liquid."
        ),
    },
    {
        "id": 2,
        "title": "SB-200 Blender troubleshooting: motor overheating",
        "text": (
            "If the SB-200 motor smells hot or shuts off during use, unplug it "
            "and let it cool for twenty minutes. Overheating usually happens "
            "when the jug is overfilled or run for more than two minutes "
            "without a pause."
        ),
    },
    {
        "id": 3,
        "title": "SB-200 Blender: clearing a blade jam",
        "text": (
            "A jam on the SB-200 is usually ice or frozen fruit stuck under the "
            "blade. Unplug the blender, remove the jug, and use the plastic "
            "tamper, never a metal spoon, to clear the jam before restarting."
        ),
    },
    {
        "id": 4,
        "title": "CM-310 Coffee maker user manual",
        "text": (
            "The CM-310 coffee maker brews up to twelve cups. Fill the water "
            "tank to the line matching the number of cups, add ground coffee "
            "to the filter basket, and press brew. The carafe has a keep warm "
            "plate that turns off after forty minutes."
        ),
    },
    {
        "id": 5,
        "title": "CM-310 Coffee maker descaling instructions",
        "text": (
            "Descale the CM-310 every three months in hard water areas. Fill "
            "the tank with equal parts water and white vinegar, run a brew "
            "cycle with no filter or grounds, then run two more cycles with "
            "plain water to rinse the lines."
        ),
    },
    {
        "id": 6,
        "title": "VX-77 Cordless vacuum user manual",
        "text": (
            "The VX-77 cordless vacuum runs for up to forty minutes on a full "
            "charge. Charge the dock for four hours before first use. Empty "
            "the dust bin after every session to keep suction strong."
        ),
    },
    {
        "id": 7,
        "title": "VX-77 Vacuum filter replacement",
        "text": (
            "Replace the VX-77 filter every three months or when suction drops "
            "noticeably. Twist the filter cap counter clockwise, pull the "
            "filter out, rinse it with cold water only, and let it air dry for "
            "twenty four hours before refitting."
        ),
    },
    {
        "id": 8,
        "title": "VX-77 Battery life and charging FAQ",
        "text": (
            "The VX-77 battery lasts around forty minutes on low power mode "
            "and twelve minutes on max power. Battery life drops with age; a "
            "battery older than two years may run for half that time."
        ),
    },
    {
        "id": 9,
        "title": "TK-900 Toaster safety instructions",
        "text": (
            "Never insert metal objects into the TK-900 toaster slots while it "
            "is plugged in. Unplug the toaster before cleaning the crumb tray. "
            "Keep the toaster clear of curtains and paper towels while in use."
        ),
    },
    {
        "id": 10,
        "title": "TK-900 Toaster: clearing a stuck bread jam",
        "text": (
            "If bread is stuck in the TK-900, unplug the toaster first. Turn "
            "it upside down and shake gently over a sink. Never use a knife or "
            "fork to pry out stuck bread while the toaster is plugged in."
        ),
    },
    {
        "id": 11,
        "title": "FAQ: How do I return a product",
        "text": (
            "Products can be returned within thirty days of delivery in their "
            "original packaging. Start a return from the order history page "
            "and print the prepaid shipping label. Refunds are issued once the "
            "item is received at the warehouse."
        ),
    },
    {
        "id": 12,
        "title": "Policy: Refunds for damaged or defective items",
        "text": (
            "An item that arrives damaged or stops working within the "
            "warranty period qualifies for a full refund or free replacement, "
            "customer's choice. Photos of the damage speed up approval but are "
            "not required."
        ),
    },
    {
        "id": 13,
        "title": "FAQ: Warranty period for appliances",
        "text": (
            "All kitchen and cleaning appliances carry a two year warranty "
            "from the date of purchase. The warranty covers manufacturing "
            "defects but not damage from drops, liquid spills outside normal "
            "use, or unauthorized repairs."
        ),
    },
    {
        "id": 14,
        "title": "FAQ: Can I cancel an order after it ships",
        "text": (
            "An order cannot be cancelled once it ships. If the order has "
            "not yet shipped, contact support right away to cancel it; "
            "cancellation may still be possible before the warehouse "
            "processes it."
        ),
    },
    {
        "id": 15,
        "title": "FAQ: International shipping times",
        "text": (
            "International orders typically arrive within seven to fourteen "
            "business days, not counting customs delays. Shipping times to "
            "remote regions can run longer during peak seasons."
        ),
    },
    {
        "id": 16,
        "title": "Policy: Data privacy and customer information",
        "text": (
            "Customer names, addresses and order history are stored only for "
            "order processing, support and fraud prevention. Payment card "
            "numbers are never stored on company servers. Customers can "
            "request a copy or deletion of their data from support."
        ),
    },
    {
        "id": 17,
        "title": "Policy: Late payment fees on installment plans",
        "text": (
            "Installment plan payments are due on the same day each month. A "
            "payment more than five days late incurs a flat fee added to the "
            "next invoice. Three consecutive late payments may cancel the "
            "remaining installment plan."
        ),
    },
    {
        "id": 18,
        "title": "Policy: Employee discount on store purchases",
        "text": (
            "Employees receive a discount on personal purchases after ninety "
            "days of employment. The discount applies to one item per month "
            "and cannot be combined with other promotions or clearance "
            "pricing."
        ),
    },
]
