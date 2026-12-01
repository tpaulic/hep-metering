# TODO

## In Progress

### OMM Auto Discovery

* [x] Automatically retrieve available OMM list after successful login
* [x] Remove manual OMM lookup requirement
* [x] Validate OMM ownership before creating entry

### OMM Dropdown Selection

* [x] Display available OMMs in Config Flow
* [x] Allow selecting OMM from dropdown list
* [x] Show OMM description if available

### Multi-OMM Support

* [x] Support multiple OMMs per user account by allowing multiple Config Entries
* [x] Create separate Home Assistant devices for each OMM
* [x] Allow multiple Config Entries
* [ ] Add optional multi-select setup flow to add several OMMs in one pass

---

## High Priority

### Device Model

* [x] Group all entities under an OMM-specific HEP device
* [x] Add device information
* [x] Add diagnostic entities
* [x] Improve entity categories

---

## HACS Release Preparation

### Repository

* [x] Finalize README.md
* [ ] Finalize LICENSE
* [x] Add screenshots
* [x] Add installation guide
* [x] Add troubleshooting guide

### Branding

* [x] Create official integration icon
* [x] Create GitHub banner
* [x] Create HACS branding assets

### Documentation

* [x] Sensor reference
* [x] Example dashboards
* [x] Calculation documentation
* [ ] Metering API documentation
* [ ] Account API documentation

---

## Financial Projection

### Completed

* [x] Detect last billed period
* [x] Keep unbilled previous month in projected balance
* [x] Add HEP Debug diagnostic sensor
* [x] Add HEP Financial Debug diagnostic sensor
* [x] Prepayment forecast until spring (balance at spring, runway, sufficiency)
* [x] HEP Elektra customer portal and tariffs

### Open

* [x] Optional planned monthly payments in the prepayment forecast
* [x] Reauthentication flow and editable metering credentials
* [ ] Persist monthly history cache across restarts
* [ ] Bridge gaps in monthly history instead of ending the forecast

---

## Home Assistant Improvements

### Diagnostics

* API status sensor
* Login status sensor
* Last successful update sensor
* Request statistics

### Sensors

* Self-consumption calculation
* Self-sufficiency calculation
* Monthly savings estimation
* Annual savings estimation
* Solar ROI calculation

---

## Future Features

### Reporting

* Daily Telegram report
* Monthly Telegram report
* PDF monthly report
* CSV export

### Energy Analytics

* Annual production analysis
* Consumption trends
* Production trends
* Forecasting

### Dashboard

* Native Home Assistant dashboard examples
* Mobile dashboard example
* Energy dashboard integration

---

## Next Development Cycle

### Planned

* [ ] First HACS default store submission
* [ ] Multi-select OMM setup flow
* [ ] Better device naming using OMM address
* [ ] API diagnostics sensors
* [ ] Persist monthly history cache across restarts
