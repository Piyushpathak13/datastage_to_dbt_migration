"""
DataStage Expression to SQL Translator

Converts DataStage transformation expressions to PostgreSQL-compatible SQL.
Handles common functions, operators, and control flow structures.
"""
import re
from typing import Optional, Dict, List, Tuple


class ExpressionTranslator:
    """
    Translates DataStage expressions to PostgreSQL SQL
    """
    
    def __init__(self):
        # Function mappings: DataStage function -> (SQL function, arg_count or -1 for variable)
        self.function_map: Dict[str, Tuple[str, int]] = {
            # String functions
            'Trim': ('TRIM', 1),
            'TrimB': ('RTRIM', 1),
            'TrimF': ('LTRIM', 1),
            'TrimLeading': ('LTRIM', 1),
            'TrimTrailing': ('RTRIM', 1),
            'Len': ('LENGTH', 1),
            'Length': ('LENGTH', 1),
            'Left': ('LEFT', 2),
            'Right': ('RIGHT', 2),
            'Mid': ('SUBSTRING', 3),
            'Substring': ('SUBSTRING', 3),
            'Index': ('POSITION', 2),
            'Upcase': ('UPPER', 1),
            'Ucase': ('UPPER', 1),
            'Upper': ('UPPER', 1),
            'Downcase': ('LOWER', 1),
            'Lcase': ('LOWER', 1),
            'Lower': ('LOWER', 1),
            'PadString': ('LPAD', 3),
            'Space': ('REPEAT', 1),
            'Str': ('REPEAT', 2),
            'Replace': ('REPLACE', 3),
            'Change': ('REPLACE', 3),
            'Convert': ('TRANSLATE', 3),
            'Soundex': ('SOUNDEX', 1),
            
            # Numeric functions
            'Abs': ('ABS', 1),
            'Ceiling': ('CEILING', 1),
            'Floor': ('FLOOR', 1),
            'Round': ('ROUND', 2),
            'Truncate': ('TRUNC', 2),
            'Trunc': ('TRUNC', 2),
            'Mod': ('MOD', 2),
            'Sqrt': ('SQRT', 1),
            'Exp': ('EXP', 1),
            'Ln': ('LN', 1),
            'Log': ('LOG', 1),
            'Power': ('POWER', 2),
            'Sign': ('SIGN', 1),
            'Sin': ('SIN', 1),
            'Cos': ('COS', 1),
            'Tan': ('TAN', 1),
            'Asin': ('ASIN', 1),
            'Acos': ('ACOS', 1),
            'Atan': ('ATAN', 1),
            
            # Date/Time functions
            'CurrentDate': ('CURRENT_DATE', 0),
            'CurrentTime': ('CURRENT_TIME', 0),
            'CurrentTimestamp': ('CURRENT_TIMESTAMP', 0),
            'DateFromDaysSince': ('DATE', 1),
            'DaysSinceFromDate': ('DATE_PART', 2),
            'Year': ('EXTRACT(YEAR FROM {})', 1),
            'Month': ('EXTRACT(MONTH FROM {})', 1),
            'Day': ('EXTRACT(DAY FROM {})', 1),
            'Hour': ('EXTRACT(HOUR FROM {})', 1),
            'Minute': ('EXTRACT(MINUTE FROM {})', 1),
            'Second': ('EXTRACT(SECOND FROM {})', 1),
            'DayOfWeek': ('EXTRACT(DOW FROM {})', 1),
            'WeekDay': ('EXTRACT(DOW FROM {})', 1),
            'YearDay': ('EXTRACT(DOY FROM {})', 1),
            'YearWeek': ('EXTRACT(WEEK FROM {})', 1),
            'DateDiff': ('AGE', 2),
            'DateAdd': ('{} + INTERVAL', 2),
            'AddToDate': ('{} + INTERVAL', 3),
            
            # Null handling
            'IsNull': ('{} IS NULL', 1),
            'IsNotNull': ('{} IS NOT NULL', 1),
            'NullToValue': ('COALESCE', 2),
            'NullToZero': ('COALESCE({}, 0)', 1),
            'NullToEmpty': ("COALESCE({}, '')", 1),
            'SetNull': ('NULL', 0),
            'Iif': ('CASE WHEN {} THEN {} ELSE {} END', 3),
            
            # Type conversion
            'StringToDate': ('TO_DATE', 2),
            'StringToTimestamp': ('TO_TIMESTAMP', 2),
            'StringToDecimal': ('CAST({} AS DECIMAL)', 1),
            'StringToNumber': ('CAST({} AS NUMERIC)', 1),
            'DateToString': ('TO_CHAR', 2),
            'TimestampToString': ('TO_CHAR', 2),
            'DecimalToString': ('CAST({} AS VARCHAR)', 1),
            'NumberToString': ('CAST({} AS VARCHAR)', 1),
            'AsInteger': ('CAST({} AS INTEGER)', 1),
            'AsDouble': ('CAST({} AS DOUBLE PRECISION)', 1),
            'AsDecimal': ('CAST({} AS DECIMAL)', 1),
            'AsDate': ('CAST({} AS DATE)', 1),
            'AsTimestamp': ('CAST({} AS TIMESTAMP)', 1),
            'AsChar': ('CAST({} AS CHAR)', 1),
            'AsVarchar': ('CAST({} AS VARCHAR)', 1),
            
            # Aggregate functions (for reference in aggregator stages)
            'Sum': ('SUM', 1),
            'Count': ('COUNT', 1),
            'Avg': ('AVG', 1),
            'Min': ('MIN', 1),
            'Max': ('MAX', 1),
            'StdDev': ('STDDEV', 1),
            'Variance': ('VARIANCE', 1),
        }
        
        # Operator mappings
        self.operator_map = {
            ':': '||',  # String concatenation
            'And': 'AND',
            'Or': 'OR',
            'Not': 'NOT',
            '<>': '!=',
            'Matches': 'SIMILAR TO',
            'Cat': '||',
        }
        
        # Special value mappings
        self.special_values = {
            '@NULL': 'NULL',
            '@TRUE': 'TRUE',
            '@FALSE': 'FALSE',
            '@SQLNULL': 'NULL',
        }
    
    def translate(self, expression: str) -> str:
        """
        Translate a DataStage expression to PostgreSQL SQL
        
        Args:
            expression: DataStage expression string
            
        Returns:
            PostgreSQL SQL expression
        """
        if not expression:
            return ''
        
        result = expression
        
        # Handle special values first
        for ds_val, sql_val in self.special_values.items():
            result = re.sub(
                rf'\b{re.escape(ds_val)}\b',
                sql_val,
                result,
                flags=re.IGNORECASE
            )
        
        # Handle If...Then...Else constructs
        result = self._translate_if_then_else(result)
        
        # Handle functions
        result = self._translate_functions(result)
        
        # Handle operators
        result = self._translate_operators(result)
        
        # Handle stage variable references (@var)
        result = self._translate_stage_variables(result)
        
        # Handle link.column references
        result = self._translate_column_references(result)
        
        # Clean up
        result = self._cleanup(result)
        
        return result
    
    def _translate_if_then_else(self, expr: str) -> str:
        """
        Convert If...Then...Else to CASE WHEN...THEN...ELSE...END
        
        DataStage: If condition Then value1 Else value2
        SQL: CASE WHEN condition THEN value1 ELSE value2 END
        """
        # Pattern for If Then Else (handle nested)
        # Simple pattern first
        pattern = r'\bIf\s+(.+?)\s+Then\s+(.+?)\s+Else\s+(.+?)(?=\s*(?:$|;|\)|,|And|Or|\bIf\b))'
        
        def replace_if(match):
            condition = match.group(1).strip()
            then_val = match.group(2).strip()
            else_val = match.group(3).strip()
            
            # Recursively translate nested If statements
            then_val = self._translate_if_then_else(then_val)
            else_val = self._translate_if_then_else(else_val)
            
            return f'CASE WHEN {condition} THEN {then_val} ELSE {else_val} END'
        
        # Apply multiple times for nested structures
        prev_expr = None
        while prev_expr != expr:
            prev_expr = expr
            expr = re.sub(pattern, replace_if, expr, flags=re.IGNORECASE | re.DOTALL)
        
        return expr
    
    def _translate_functions(self, expr: str) -> str:
        """Translate DataStage functions to SQL"""
        result = expr
        
        for ds_func, (sql_func, arg_count) in self.function_map.items():
            # Pattern to match function calls
            pattern = rf'\b{ds_func}\s*\('
            
            # Limit iterations to prevent infinite loops
            max_iterations = 10
            iteration = 0
            while re.search(pattern, result, re.IGNORECASE) and iteration < max_iterations:
                prev_result = result
                result = self._replace_function(result, ds_func, sql_func, arg_count)
                # Break if no change was made (prevents infinite loop)
                if result == prev_result:
                    break
                iteration += 1
        
        return result
    
    def _replace_function(self, expr: str, ds_func: str, sql_func: str, arg_count: int) -> str:
        """Replace a single function occurrence"""
        pattern = rf'\b{ds_func}\s*\('
        match = re.search(pattern, expr, re.IGNORECASE)
        
        if not match:
            return expr
        
        start_idx = match.start()
        paren_start = match.end() - 1
        
        # Find matching closing parenthesis
        paren_count = 1
        idx = paren_start + 1
        while idx < len(expr) and paren_count > 0:
            if expr[idx] == '(':
                paren_count += 1
            elif expr[idx] == ')':
                paren_count -= 1
            idx += 1
        
        if paren_count != 0:
            return expr  # Unbalanced parentheses
        
        paren_end = idx - 1
        args_str = expr[paren_start + 1:paren_end]
        
        # Parse arguments (handle nested parentheses and commas)
        args = self._parse_arguments(args_str)
        
        # Build SQL function call
        if '{}' in sql_func:
            # Special formatting for functions like EXTRACT
            if sql_func.count('{}') == 1 and len(args) >= 1:
                sql_call = sql_func.format(args[0])
            elif sql_func.count('{}') == 2 and len(args) >= 2:
                sql_call = sql_func.format(args[0], args[1])
            elif sql_func.count('{}') == 3 and len(args) >= 3:
                sql_call = sql_func.format(args[0], args[1], args[2])
            else:
                sql_call = f"{sql_func.split('(')[0]}({', '.join(args)})"
        elif arg_count == 0:
            sql_call = sql_func
        else:
            sql_call = f"{sql_func}({', '.join(args)})"
        
        # Replace in expression
        result = expr[:start_idx] + sql_call + expr[paren_end + 1:]
        
        return result
    
    def _parse_arguments(self, args_str: str) -> List[str]:
        """Parse comma-separated arguments, respecting parentheses and quotes"""
        args = []
        current_arg = ''
        paren_depth = 0
        in_string = False
        string_char = None
        
        for i, char in enumerate(args_str):
            if char in ('"', "'") and (i == 0 or args_str[i-1] != '\\'):
                if not in_string:
                    in_string = True
                    string_char = char
                elif char == string_char:
                    in_string = False
            
            if not in_string:
                if char == '(':
                    paren_depth += 1
                elif char == ')':
                    paren_depth -= 1
                elif char == ',' and paren_depth == 0:
                    args.append(current_arg.strip())
                    current_arg = ''
                    continue
            
            current_arg += char
        
        if current_arg.strip():
            args.append(current_arg.strip())
        
        return args
    
    def _translate_operators(self, expr: str) -> str:
        """Translate DataStage operators to SQL"""
        result = expr
        
        # String concatenation : to ||
        result = re.sub(r'(?<=["\'])\s*:\s*(?=["\'])', ' || ', result)
        result = re.sub(r'(?<=\))\s*:\s*(?=\w)', ' || ', result)
        result = re.sub(r'(?<=\w)\s*:\s*(?=\w)', ' || ', result)
        result = re.sub(r'(?<=\w)\s*:\s*(?=\()', ' || ', result)
        result = re.sub(r'(?<=\w)\s*:\s*(?=["\'])', ' || ', result)
        result = re.sub(r'(?<=["\'])\s*:\s*(?=\w)', ' || ', result)
        
        # Logical operators
        result = re.sub(r'\bAnd\b', 'AND', result, flags=re.IGNORECASE)
        result = re.sub(r'\bOr\b', 'OR', result, flags=re.IGNORECASE)
        result = re.sub(r'\bNot\s+', 'NOT ', result, flags=re.IGNORECASE)
        
        # Comparison operators
        result = result.replace('<>', '!=')
        
        return result
    
    def _translate_stage_variables(self, expr: str) -> str:
        """
        Translate stage variable references (@variable)
        Convert to parameter references or remove @
        """
        # Remove @ prefix from variables (except special values already handled)
        result = re.sub(r'@(\w+)', r'\1', expr)
        return result
    
    def _translate_column_references(self, expr: str) -> str:
        """
        Translate link.column references
        DataStage: InputLink.ColumnName
        SQL: Just ColumnName (or alias.ColumnName)
        """
        # Pattern: word.word (link.column)
        # Keep as is for SQL compatibility
        return expr
    
    def _cleanup(self, expr: str) -> str:
        """Clean up the translated expression"""
        # Remove double spaces
        result = re.sub(r'\s+', ' ', expr)
        
        # Fix any broken parentheses
        result = result.strip()
        
        return result
    
    def translate_filter_condition(self, condition: str) -> str:
        """
        Translate a DataStage filter condition to SQL WHERE clause
        """
        sql_condition = self.translate(condition)
        
        # Ensure proper SQL syntax
        sql_condition = sql_condition.strip()
        
        return sql_condition
    
    def translate_derivation(self, derivation: str, column_name: str) -> str:
        """
        Translate a column derivation to SQL expression
        
        Args:
            derivation: DataStage derivation expression
            column_name: Target column name
            
        Returns:
            SQL expression like 'expr AS column_name'
        """
        if not derivation:
            return column_name
        
        sql_expr = self.translate(derivation)
        
        # If expression is just the column name itself, don't add AS
        if sql_expr.strip().lower() == column_name.lower():
            return column_name
        
        return f"{sql_expr} AS {column_name}"
    
    def translate_aggregation(self, agg_function: str, column: str) -> str:
        """
        Translate DataStage aggregation to SQL
        
        Args:
            agg_function: Aggregation function name (Sum, Count, etc.)
            column: Column to aggregate
            
        Returns:
            SQL aggregation expression
        """
        sql_func = agg_function.upper()
        
        # Map common variations
        func_map = {
            'TOTAL': 'SUM',
            'AVERAGE': 'AVG',
            'MINIMUM': 'MIN',
            'MAXIMUM': 'MAX',
            'COUNTDISTINCT': 'COUNT(DISTINCT',
        }
        
        if sql_func in func_map:
            sql_func = func_map[sql_func]
        
        if sql_func == 'COUNT(DISTINCT':
            return f"COUNT(DISTINCT {column})"
        
        return f"{sql_func}({column})"


# Convenience function
def translate_expression(expression: str) -> str:
    """
    Translate a DataStage expression to PostgreSQL SQL
    
    Args:
        expression: DataStage expression string
        
    Returns:
        PostgreSQL SQL expression
    """
    translator = ExpressionTranslator()
    return translator.translate(expression)
