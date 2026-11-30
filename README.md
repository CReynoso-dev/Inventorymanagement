# Inventory Management

A backend-focused inventory management application designed to help small businesses track inventory, customers, and sales while remaining simple enough for users with limited technical experience.

The project is being developed as a REST API using Python 3.14, FastAPI, SQLAlchemy, Pydantic, and SQLite. A PySide6 desktop interface is also included as an unfinished client-side prototype and may later be connected to the API.

> **Project Status:** Active Development  
> The service uses a transaction manager, validates inputs with Pydantic, and returns records with their generated IDs. The pytest suite exercises the transaction boundary, repository and service behavior, and all eight product and customer endpoints.

---

## Project Goals

Many inventory systems provide extensive functionality but can be difficult to configure or operate for smaller businesses.

This project aims to provide:

- Simple inventory tracking
- Sales tracking
- Customer management
- Low-friction setup
- An interface that is approachable for users with limited technical experience
- A backend architecture that can support multiple client applications

The long-term goal is to separate the backend from the user interface so that inventory operations can be accessed through a REST API.

---

## Current Features

### Database Models

The application currently uses SQLAlchemy ORM models for managing core business entities, including:

- Products
- Customers
- Sales
- Relationships between customers and their sales

UUIDs are used as primary identifiers for database records. The customer-to-sales relationship is defined in the ORM and backed by a foreign key.

Sales processing, sale line items, and inventory updates through sales are still planned.

### Repository Layer

Database operations are separated into a repository layer responsible for interacting with SQLAlchemy.

Current repository functionality includes:

- Adding products
- Adding customers
- Searching for products
- Searching for customers
- Editing product information
- Editing customer information
- Deleting products
- Deleting customers

Basic product and customer CRUD operations are implemented. Name searches use prefix matching and return matching records, while edits and deletions identify records by UUID.

Each repository method receives a SQLAlchemy session from the service. Inserts call `flush()` so the generated UUID is available before commit. Edits and deletions use SQL `RETURNING` to retrieve the affected record. The transaction manager owns the commit, rollback, and session cleanup.

### Service Layer

The service layer sits between the application interface and repository layer.

Current service functionality includes:

- Product and customer creation, lookup, editing, and deletion through the repository
- Validating product and customer creation and edits with shared Pydantic models
- Validating edit and delete identifiers as UUIDv4
- Applying only non-null edit fields, including valid values such as `quantity=0`
- Converting database results into `ProductDTO` and `CustomerDTO` objects while the session is open

The repository and transaction manager are passed to the service through its constructor. Each service operation opens a transaction and passes its session to the repository.

### Automated Tests

From the repository root, use uv to install the locked dependencies and run pytest with Python 3.14.

```bash
uv sync --locked
uv run --locked pytest
```

Use `uv run --locked pytest tests/test_api.py` to run the HTTP tests or `uv run --locked pytest --cov --cov-report=term-missing` to report backend line and branch coverage.

- Database tests cover schema initialization, UUIDs, foreign key enforcement, and deletion of a customer’s sales.
- Repository and transaction tests cover session-scoped writes, returned records, commit, rollback, and session cleanup.
- Schema and service tests cover input boundaries, UUIDv4 validation, normalization, partial edits, and DTOs.
- HTTP tests exercise the FastAPI lifespan, all eight CRUD routes, and validation and missing-record responses. The tests use temporary SQLite databases and FastAPI's test client.

### FastAPI REST API

**Status: Product and Customer CRUD Implemented**

FastAPI is integrated with the existing service and repository layers. The routes in `SRC/API/API_TEST.py` expose the following operations.

| Operation | Products | Customers | Successful response |
| --- | --- | --- | --- |
| Create | `POST /item/create` | `POST /customer/create` | Created record with its UUID |
| Search by name prefix | `GET /item/{item_name}` | `GET /customer/{customer_name}` | List of matching records |
| Edit by UUID | `PUT /item/{product_id}/edit` | `PUT /customer/{customer_id}/edit` | Updated record |
| Delete by UUID | `DELETE /item/{product_id}/delete` | `DELETE /customer/{customer_id}/delete` | One-element list containing the deleted record |

Separate Pydantic models validate creates and partial updates. A product UPC must be a string of exactly 12 ASCII digits, so `"012345678905"` retains its leading zero. Quantity and price accept integers from 0 through 10,000. Customer models validate email addresses and US phone numbers. Search routes use dedicated response models.

All eight routes return `200` on success. A name search with no matches or an edit or delete for an unknown UUID returns `404`. An invalid UUID, an invalid field, or an edit containing only omitted or null fields returns `422`.

**Run the API locally**

From the repository root, start the API with uv.

```bash
uv run --locked uvicorn SRC.API.API_TEST:app --reload
```

The API creates the tables in `SRC/Database/store.db` at startup. Open [Swagger UI](http://127.0.0.1:8000/docs) to try the routes.

**Planned API work**

- Add dedicated product and customer retrieval by UUID.
- Refine response models and HTTP status codes for writes.
- Add sales creation and retrieval, including automatic stock adjustments when a sale is recorded.

The API is intended to allow different clients to communicate with the same backend without depending directly on the database implementation.

### PySide6 Client

**Status: Unfinished Client-Side Prototype**

The repository contains an earlier PySide6 graphical interface developed before the project transitioned toward an API-based architecture.

The GUI may eventually be refactored into a client application that communicates with the FastAPI backend rather than directly accessing application services.

### Barcode Scanner Support

The project also contains early barcode-scanner functionality intended to support faster product lookup and inventory operations.

---

## Architecture

The application follows a layered architecture separating HTTP handling, application logic, database operations, and persistence.

```text
Client
   |
   v
FastAPI
   |
   v
Pydantic Request Validation
   |
   v
Service Layer
   |
   v
Repository Layer
   |
   v
SQLAlchemy ORM
   |
   v
SQLite Database
```

Each layer has a separate responsibility:

**API Layer**  
Receives HTTP requests, uses Pydantic request and response models, calls service methods, and returns HTTP responses.

**Service Layer**  
Handles application logic, validation, and business rules.

**Repository Layer**  
Handles database queries and persistence operations using SQLAlchemy.

**Database Layer**  
Defines SQLAlchemy models, relationships, sessions, and database configuration.

**Transaction Management**

`Transaction_manager.start_transaction()` obtains a fresh session from the database’s `sessionmaker`. It commits when the service operation succeeds, rolls back and re-raises the exception when it fails, and always closes the session. A future sale can use this boundary to record line items and adjust stock together.

---

## Technology Stack

- **Python 3.14** — Primary programming language
- **FastAPI** — REST API and dependency injection
- **SQLAlchemy** — ORM and database interaction
- **SQLite** — Current development database
- **Pydantic v2** — Request validation, response models, and data transfer objects
- **pytest** — Backend unit and integration tests
- **PySide6** — Desktop client prototype
- **UUIDv4** — Record identifiers
- **Git / GitHub** — Version control

---

## Project Structure

```text
Inventorymanagement/
|
|-- SRC/
|   |-- API/
|   |   |-- API_TEST.py
|   |   |-- main.py
|   |
|   |-- Custom_Exceptions/
|   |   |-- Custom_Error.py
|   |   |-- Exception_handler.py
|   |
|   |-- Database/
|   |   |-- database.py
|   |
|   |-- Repo/
|   |   |-- Repository.py
|   |
|   |-- Schema/
|   |   |-- DTO_models/dto_models.py
|   |   |-- request_models/request_models.py
|   |   |-- response_models/response_models.py
|   |
|   |-- Service/
|   |   |-- Service.py
|   |
|   |-- Transaction_manager/
|       |-- Transaction_manager.py
|
|-- GUI/
|   |-- Unfinished PySide6 client prototype
|
|-- Scanner/
|   |-- Early barcode scanner functionality
|
|-- tests/
|   |-- conftest.py
|   |-- test_api.py
|   |-- test_database.py
|   |-- test_exception_handlers.py
|   |-- test_repository.py
|   |-- test_schemas.py
|   |-- test_service.py
|   |-- test_transaction_manager.py
|
|-- README.md
```

The project structure continues to evolve as transaction management, API functionality, and automated testing are improved.

---

## Development Roadmap

Planned development includes:

- [x] Initial inventory database functionality
- [x] Repository and service layer separation
- [x] SQLAlchemy ORM integration
- [x] UUID-based database identifiers
- [x] Initial model relationships
- [x] Implement basic product and customer repository CRUD operations
- [x] Refactor the product and customer service layer to use the repository
- [x] Add Pydantic request and response models
- [x] Build initial FastAPI CRUD endpoints
- [x] Connect FastAPI endpoints to the service layer
- [x] Implement basic FastAPI dependency injection
- [x] Refine database session lifecycle and ownership
- [x] Implement coordinated transaction management
- [x] Remove transaction commits from individual repository operations
- [x] Validate UUIDv4 identifiers, 12-digit UPCs, customer contact details, and numeric ranges
- [x] Return product and customer DTOs from service operations
- [x] Add meaningful business exceptions and HTTP error responses
- [x] Refine partial-update behavior
- [ ] Improve API response structures and HTTP status codes
- [ ] Add dedicated UUID-based retrieval endpoints
- [x] Refactor and repair repository and service CRUD tests
- [x] Add failure-case and edge-case tests
- [x] Improve test isolation, cleanup, and default test discovery
- [x] Add FastAPI integration tests
- [ ] Implement sales and sale-line-item functionality
- [ ] Add inventory quantity updates through sales
- [ ] Improve barcode scanner integration
- [ ] Connect a client application to the REST API
- [ ] Add authentication and authorization
- [ ] Migrate from SQLite to PostgreSQL
- [ ] Containerize the application with Docker
- [ ] Deploy the backend to a cloud environment
- [ ] Explore simple product importing from structured files such as spreadsheets

---

## What I'm Learning

This project began as a smaller Python desktop application and is being progressively redesigned into a backend application with clearer separation of responsibilities.

Through the project, I am developing practical experience with:

- REST API design
- FastAPI
- Pydantic request and response models
- SQLAlchemy ORM
- Relational database design
- Primary and foreign keys
- One-to-many relationships
- Repository and service patterns
- Dependency injection
- Separation of concerns
- CRUD operations
- Data validation
- UUID identifiers
- Database sessions and transactions
- Application architecture
- Refactoring an existing codebase
- Git-based iterative development
- Automated testing with pytest and assertions

One of the main goals of the project is not only to build working functionality, but to continually improve the architecture as I learn more about backend software engineering.

---

## Current Development Focus

The SQLAlchemy models, basic product and customer repository operations, service methods, Pydantic models, and initial FastAPI CRUD endpoints are implemented.

Session ownership, transaction boundaries, and partial updates are implemented and covered by automated tests.

The development sequence is:

```text
SQLAlchemy Models — Implemented
        |
        v
Product and Customer Repository CRUD — Implemented
        |
        v
Product and Customer Service Layer — Implemented
        |
        v
Pydantic Request and Response Models — Implemented
        |
        v
FastAPI CRUD Endpoints — Implemented
        |
        v
Session Lifecycle Management — Implemented
        |
        v
Transaction Coordination — Implemented
        |
        v
Product and Customer Error Handling and Validation — Implemented
        |
        v
Automated CRUD Tests — Implemented
        |
        v
Expanded Testing and Sales Functionality — Planned
```

---

## Future Direction

The long-term goal is to make the backend independent from any individual user interface.

This would allow clients such as:

- Desktop applications
- Web applications
- Mobile applications
- Barcode-scanning interfaces

to interact with the same inventory system through an HTTP API.

Additional future functionality may include reporting, inventory alerts, sales analytics, easier data importing, PostgreSQL support, Docker deployment, and cloud hosting.

---

## Author

**Christian Reynoso**  
Computer Science Student | Backend Development | Python

GitHub: **CReynoso-dev**
