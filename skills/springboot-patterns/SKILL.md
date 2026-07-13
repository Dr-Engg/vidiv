---
name: springboot-patterns
description: Spring Boot patterns including JPA repositories, REST controllers, layered services, and configuration
---

# Spring Boot Patterns

## Layered Architecture

```
src/main/java/com/example/app/
  config/          # @Configuration beans
  controller/      # @RestController — thin, delegates to service
  service/         # @Service — business logic, transaction boundaries
  repository/      # @Repository — JPA data access
  model/
    entity/        # @Entity JPA classes (never returned from a controller)
    dto/           # request/response shapes
    mapper/        # MapStruct or hand-written entity <-> DTO conversion
  exception/       # @ControllerAdvice, domain exceptions
  security/        # SecurityFilterChain, JWT filters
```

Each layer only talks to the one below it: controllers call services, services call
repositories. This is what keeps a change to the persistence model (a renamed
column, a new join) from rippling into HTTP-layer code — the DTO layer absorbs it.

## REST Controller

```java
@RestController
@RequestMapping("/api/v1/orders")
@RequiredArgsConstructor
public class OrderController {

    private final OrderService orderService;

    @GetMapping
    public Page<OrderResponse> list(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        return orderService.findAll(PageRequest.of(page, size));
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public OrderResponse create(@Valid @RequestBody CreateOrderRequest request) {
        return orderService.create(request);
    }

    @GetMapping("/{id}")
    public OrderResponse getById(@PathVariable UUID id) {
        return orderService.findById(id);
    }
}
```

The controller's only jobs are: bind HTTP concerns (path/query params, request body,
status codes) and call exactly one service method. `@Valid` triggers Bean Validation
on `CreateOrderRequest` before the method body runs — a controller full of manual
null/range checks is a sign validation annotations were skipped.

## JPA Entity and Repository

```java
@Entity
@Table(name = "orders")
@Getter @Setter @NoArgsConstructor
public class Order {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL, orphanRemoval = true)
    private List<OrderItem> items = new ArrayList<>();

    @Enumerated(EnumType.STRING) // never EnumType.ORDINAL — reordering the enum silently corrupts stored data
    private OrderStatus status = OrderStatus.PENDING;

    @CreationTimestamp
    private Instant createdAt;
}

public interface OrderRepository extends JpaRepository<Order, UUID> {

    @Query("SELECT o FROM Order o JOIN FETCH o.items WHERE o.customer.id = :customerId")
    List<Order> findByCustomerWithItems(@Param("customerId") UUID customerId);

    @EntityGraph(attributePaths = {"customer", "items"})
    Optional<Order> findWithDetailsById(UUID id);
}
```

Default every `@ManyToOne`/`@OneToMany` to `FetchType.LAZY`. Eager fetching pulls
in associations you didn't ask for on every load of the owning entity — cheap on a
single row, expensive the moment that entity shows up inside a list endpoint and
Hibernate eagerly joins (or worse, N+1-selects) an association nobody on that screen
needed. `JOIN FETCH` and `@EntityGraph` are how you opt specific queries *back* into
eager loading for the one code path that actually needs the association, without
paying for it everywhere else.

## Service Layer

```java
@Service
@Transactional(readOnly = true) // class-level default: most service methods only read
@RequiredArgsConstructor
public class OrderService {

    private final OrderRepository orderRepository;
    private final OrderMapper orderMapper;
    private final EventPublisher eventPublisher;

    public OrderResponse findById(UUID id) {
        Order order = orderRepository.findWithDetailsById(id)
                .orElseThrow(() -> new ResourceNotFoundException("Order", id));
        return orderMapper.toResponse(order);
    }

    @Transactional // overrides the class default for this write path
    public OrderResponse create(CreateOrderRequest request) {
        Order order = orderMapper.toEntity(request);
        order = orderRepository.save(order);
        eventPublisher.publish(new OrderCreatedEvent(order.getId()));
        return orderMapper.toResponse(order);
    }
}
```

`@Transactional(readOnly = true)` at the class level isn't just documentation: it
lets Hibernate skip dirty-checking on the persistence context and lets some drivers
route the connection to a read replica, so getting it right on every read method has
a real throughput benefit, not just clarity. Methods that write override it with a
plain `@Transactional`, which opens a read-write transaction bounded to that one
method call — keep that scope as small as possible, since the underlying DB
connection is checked out of the pool for the transaction's full duration; a
transaction held open across a slow external call (an HTTP request, a queue publish)
is a common way to exhaust the connection pool under load. Publishing the domain
event *inside* the transaction here means a rollback also "un-publishes" it in
effect (the event never gets read by anything outside this method until commit,
assuming a transactional outbox or `@TransactionalEventListener` — a naive
in-process publish here can still fire before commit and needs its own review).

## Global Exception Handler

```java
@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler(ResourceNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public ProblemDetail handleNotFound(ResourceNotFoundException ex) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.NOT_FOUND, ex.getMessage());
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public ProblemDetail handleValidation(MethodArgumentNotValidException ex) {
        ProblemDetail detail = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        Map<String, String> errors = ex.getFieldErrors().stream()
                .collect(Collectors.toMap(
                        FieldError::getField,
                        fe -> fe.getDefaultMessage() == null ? "invalid" : fe.getDefaultMessage(),
                        (a, b) -> a)); // keep the first message if a field has multiple violations
        detail.setProperty("errors", errors);
        return detail;
    }
}
```

`@RestControllerAdvice` centralizes exception-to-HTTP-response mapping so no
individual controller method needs a `try/catch` for cross-cutting failure modes —
each `@ExceptionHandler` is one arm of a type-based dispatch table that Spring
resolves by walking up the thrown exception's class hierarchy to the most specific
matching handler. `ProblemDetail` (RFC 7807) gives every error response the same
`type`/`title`/`status`/`detail` shape, which is what lets a single client-side
error handler work across every endpoint instead of parsing bespoke JSON per error
type. `Collectors.toMap` needs an explicit merge function whenever a field could
plausibly have two violations (e.g., both `@NotBlank` and `@Size` failing on the
same field) — without one, the collector throws `IllegalStateException` on the
duplicate key at exactly the moment you're trying to report a validation error.

## Anti-Patterns

- Injecting `JpaRepository` straight into a controller, skipping the service's transaction boundary and business rules.
- `FetchType.EAGER` as a relationship's default rather than an opt-in for one query.
- Returning `@Entity` objects from a controller — couples the wire format to the schema and risks lazy-loading exceptions serializing outside a transaction.
- A service method that reads doing so inside a read-write `@Transactional`, holding a connection longer and blocking replica routing for no benefit.
- `catch (Exception e)` instead of the specific exception types a call site can actually recover from.
- Configuration values hardcoded in source instead of `@Value` / `@ConfigurationProperties`, which also makes per-environment overrides impossible without a rebuild.

## Checklist

- [ ] Controllers are thin; all business logic lives in `@Service` classes
- [ ] JPA relationships default to `FetchType.LAZY`; eager loading is opt-in per query
- [ ] DTOs cross the controller boundary, never raw entities
- [ ] `@Transactional(readOnly = true)` at the class level, overridden per write method
- [ ] Request DTOs carry Bean Validation annotations (`@Valid`, `@NotNull`, `@Size`)
- [ ] `@RestControllerAdvice` returns `ProblemDetail` (RFC 7807) for all error responses
- [ ] `JOIN FETCH` / `@EntityGraph` used where a list endpoint would otherwise N+1
- [ ] Integration tests use `@SpringBootTest` with Testcontainers against a real database
