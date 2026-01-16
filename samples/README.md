# Sample DataStage Files

This folder contains sample DataStage (.dsx) files for testing the DataStage to DBT Converter.

## Files

### 1. sample_customer_transform.dsx
**Description:** Basic customer transformation job  
**Stages:**
- Sequential File (source)
- Transformer (string functions, conditional logic)
- Filter (WHERE clause)
- PostgreSQL Connector (target)

**Features Demonstrated:**
- `Upcase()`, `Downcase()`, `Trim()` functions
- `If...Then...Else` conditional logic
- `CurrentDate()` function
- Filter conditions

---

### 2. sample_orders_aggregation.dsx
**Description:** Order aggregation job with calculations  
**Stages:**
- Sequential File (source)
- Transformer (calculations, date functions)
- Aggregator (GROUP BY with SUM, COUNT)
- PostgreSQL Connector (target)

**Features Demonstrated:**
- Arithmetic expressions
- `NullToValue()` null handling
- `Year()`, `Month()` date extraction
- Aggregation functions (Sum, Count)
- GROUP BY columns

---

### 3. sample_customer_orders_join.dsx
**Description:** Join customers with orders  
**Stages:**
- DB2 Connector (customers source)
- DB2 Connector (orders source)
- Join (LEFT JOIN on customer_id)
- Transformer (data cleansing)
- PostgreSQL Connector (target)

**Features Demonstrated:**
- Multiple source stages
- LEFT JOIN with join keys
- `Round()` function
- `NullToValue()` for default values
- Combined transformations

---

## Usage

1. Open the DataStage to DBT Converter at http://localhost:8501
2. Click "Browse files" and select any `.dsx` file from this folder
3. Click "Convert to DBT"
4. Review the generated SQL and schema.yml
5. Download individual files or the complete ZIP package
