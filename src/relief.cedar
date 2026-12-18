// A coordinator can release a reservation only while a volunteer is available.
permit (
    principal == Role::"coordinator",
    action == Action::"reserve",
    resource is Allocation
) when {
    context.available > 0 &&
    context.count > 0 &&
    context.count <= context.stock &&
    context.count <= context.need
};

// A courier cannot certify their own delivery.
permit (
    principal is Shelter,
    action == Action::"verify",
    resource is Delivery
) when {
    context.awaiting && principal == context.destination
};
