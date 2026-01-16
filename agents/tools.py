"""
Agent Tools for DataStage to DBT Conversion

Custom tools that AI agents can use to analyze DataStage files,
generate DBT models, and validate outputs.
"""
from typing import List, Dict, Any, Optional
from langchain.tools import BaseTool
from pydantic import BaseModel, Field
import json

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.datastage_models import DSJob, DSStage, DSColumn
from models.dbt_models import DBTModel, DBTProject
from parsers.dsx_parser import parse_dsx_file
from parsers.expression_parser import ExpressionTranslator
from generators.dbt_model_generator import DBTModelGenerator
from generators.schema_generator import generate_schema_yml


class AnalyzeDSXInput(BaseModel):
    """Input schema for DSX analysis tool"""
    dsx_content: str = Field(description="The raw content of the DSX file as a string")


class AnalyzeDSXTool(BaseTool):
    """Tool to analyze and parse DataStage DSX files"""
    
    name: str = "analyze_datastage_file"
    description: str = """Analyzes a DataStage DSX file and extracts its structure.
    Returns information about stages, links, columns, and transformations.
    Use this tool first to understand what the DataStage job does."""
    args_schema: type[BaseModel] = AnalyzeDSXInput
    
    def _run(self, dsx_content: str) -> str:
        """Parse and analyze the DSX file"""
        try:
            # Parse the DSX content
            content_bytes = dsx_content.encode('utf-8')
            job = parse_dsx_file(content_bytes)
            
            # Build analysis report
            analysis = {
                "job_name": job.name,
                "job_type": job.job_type,
                "total_stages": len(job.stages),
                "total_links": len(job.links),
                "stages": [],
                "data_flow": [],
                "transformations": [],
                "sources": [],
                "targets": []
            }
            
            for stage in job.stages:
                stage_info = {
                    "name": stage.name,
                    "type": stage.stage_type,
                    "columns": [{"name": c.name, "type": c.sql_type, "derivation": c.derivation} 
                               for c in stage.columns],
                    "input_links": stage.input_links,
                    "output_links": stage.output_links
                }
                
                # Extract transformations
                for key, value in stage.properties.items():
                    if key.startswith('derivation_'):
                        col_name = key.replace('derivation_', '')
                        analysis["transformations"].append({
                            "stage": stage.name,
                            "column": col_name,
                            "expression": value
                        })
                
                # Identify sources and targets
                if stage.stage_type in ('SequentialFile', 'Database', 'DataSet', 'DB2Connector', 
                                        'ODBCConnector', 'PostgreSQLConnector'):
                    if not stage.input_links:
                        analysis["sources"].append({
                            "stage": stage.name,
                            "table": stage.table_name or stage.properties.get('TableName', 'unknown'),
                            "schema": stage.schema_name or stage.properties.get('Schema', 'raw')
                        })
                    elif not stage.output_links:
                        analysis["targets"].append({
                            "stage": stage.name,
                            "table": stage.table_name or stage.properties.get('TableName', 'unknown'),
                            "schema": stage.schema_name or stage.properties.get('Schema', 'analytics')
                        })
                
                # Stage-specific info
                if stage.stage_type == 'Join':
                    stage_info["join_type"] = stage.join_type
                    stage_info["join_keys"] = stage.join_keys
                elif stage.stage_type == 'Filter':
                    stage_info["filter_condition"] = stage.filter_condition
                elif stage.stage_type == 'Aggregator':
                    stage_info["group_by"] = stage.group_by_columns
                    stage_info["aggregations"] = stage.aggregations
                
                analysis["stages"].append(stage_info)
            
            # Build data flow
            for link in job.links:
                analysis["data_flow"].append({
                    "from": link.source_stage,
                    "to": link.target_stage,
                    "link_name": link.name
                })
            
            return json.dumps(analysis, indent=2)
            
        except Exception as e:
            return json.dumps({"error": str(e)})


class TranslateExpressionInput(BaseModel):
    """Input schema for expression translation"""
    expression: str = Field(description="DataStage expression to translate to SQL")
    target_dialect: str = Field(default="postgresql", description="Target SQL dialect")


class TranslateExpressionTool(BaseTool):
    """Tool to translate DataStage expressions to SQL"""
    
    name: str = "translate_expression"
    description: str = """Translates a DataStage expression to PostgreSQL SQL.
    Use this tool to convert individual expressions like 'If status = 'ACTIVE' Then 1 Else 0'
    or functions like 'Upcase(Trim(name))' to their SQL equivalents."""
    args_schema: type[BaseModel] = TranslateExpressionInput
    
    def _run(self, expression: str, target_dialect: str = "postgresql") -> str:
        """Translate the expression"""
        try:
            translator = ExpressionTranslator()
            sql_expr = translator.translate(expression)
            return json.dumps({
                "original": expression,
                "sql": sql_expr,
                "dialect": target_dialect
            })
        except Exception as e:
            return json.dumps({"error": str(e), "original": expression})


class GenerateDBTModelInput(BaseModel):
    """Input schema for DBT model generation"""
    job_analysis: str = Field(description="JSON string from analyze_datastage_file tool")
    model_name: str = Field(description="Name for the DBT model")
    materialization: str = Field(default="table", description="DBT materialization type")
    target_schema: str = Field(default="public", description="Target database schema")


class GenerateDBTModelTool(BaseTool):
    """Tool to generate DBT model SQL"""
    
    name: str = "generate_dbt_model"
    description: str = """Generates a DBT model SQL file from the analyzed DataStage job.
    Use this after analyzing the DSX file to create the actual DBT model.
    Returns the SQL content for the DBT model."""
    args_schema: type[BaseModel] = GenerateDBTModelInput
    
    _dsx_content: Optional[bytes] = None
    
    def set_dsx_content(self, content: bytes):
        """Set the original DSX content for parsing"""
        self._dsx_content = content
    
    def _run(self, job_analysis: str, model_name: str, 
             materialization: str = "table", target_schema: str = "public") -> str:
        """Generate the DBT model"""
        try:
            if self._dsx_content:
                job = parse_dsx_file(self._dsx_content)
            else:
                # Try to reconstruct from analysis
                analysis = json.loads(job_analysis)
                # Use basic generation
                return json.dumps({
                    "error": "DSX content not available. Please re-analyze the file."
                })
            
            generator = DBTModelGenerator(target_schema)
            project = generator.generate(job, model_name=model_name)
            
            result = {
                "models": [],
                "schema_yml": ""
            }
            
            for model in project.models:
                result["models"].append({
                    "name": model.name,
                    "sql": model.sql_content,
                    "materialization": materialization
                })
            
            result["schema_yml"] = generate_schema_yml(project)
            
            return json.dumps(result, indent=2)
            
        except Exception as e:
            return json.dumps({"error": str(e)})


class ValidateDBTModelInput(BaseModel):
    """Input schema for DBT model validation"""
    sql_content: str = Field(description="The DBT model SQL content to validate")


class ValidateDBTModelTool(BaseTool):
    """Tool to validate generated DBT models"""
    
    name: str = "validate_dbt_model"
    description: str = """Validates a DBT model SQL for common issues.
    Checks for syntax patterns, proper Jinja usage, and DBT best practices.
    Use this to verify the generated model before finalizing."""
    args_schema: type[BaseModel] = ValidateDBTModelInput
    
    def _run(self, sql_content: str) -> str:
        """Validate the DBT model"""
        issues = []
        warnings = []
        suggestions = []
        
        # Check for config block
        if '{{ config(' not in sql_content:
            issues.append("Missing {{ config() }} block")
        
        # Check for source/ref usage
        has_source = '{{ source(' in sql_content
        has_ref = '{{ ref(' in sql_content
        
        if not has_source and not has_ref:
            warnings.append("No {{ source() }} or {{ ref() }} found - model may have hardcoded table names")
        
        # Check for SELECT statement
        if 'SELECT' not in sql_content.upper():
            issues.append("No SELECT statement found")
        
        # Check for CTE usage (best practice)
        if 'WITH ' not in sql_content.upper():
            suggestions.append("Consider using CTEs (WITH clause) for better readability")
        
        # Check for final SELECT *
        lines = sql_content.strip().split('\n')
        last_select = None
        for line in reversed(lines):
            if 'SELECT' in line.upper():
                last_select = line
                break
        
        if last_select and 'SELECT *' in last_select.upper():
            suggestions.append("Final SELECT uses *, consider explicitly listing columns")
        
        # Check Jinja syntax
        open_braces = sql_content.count('{{')
        close_braces = sql_content.count('}}')
        if open_braces != close_braces:
            issues.append(f"Unbalanced Jinja braces: {open_braces} opening, {close_braces} closing")
        
        # Check for common SQL issues
        if 'GROUP BY' in sql_content.upper() and 'HAVING' not in sql_content.upper():
            if sql_content.upper().count('SELECT') > 1:
                suggestions.append("Consider adding HAVING clause for aggregate filters if needed")
        
        result = {
            "valid": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
            "suggestions": suggestions,
            "summary": f"Found {len(issues)} issues, {len(warnings)} warnings, {len(suggestions)} suggestions"
        }
        
        return json.dumps(result, indent=2)


class OptimizeDBTModelInput(BaseModel):
    """Input schema for model optimization"""
    sql_content: str = Field(description="The DBT model SQL to optimize")
    optimization_goals: List[str] = Field(
        default=["readability", "performance"],
        description="Optimization goals: readability, performance, maintainability"
    )


class OptimizeDBTModelTool(BaseTool):
    """Tool to suggest optimizations for DBT models"""
    
    name: str = "suggest_optimizations"
    description: str = """Analyzes a DBT model and suggests optimizations.
    Can focus on readability, performance, or maintainability.
    Returns specific suggestions for improving the model."""
    args_schema: type[BaseModel] = OptimizeDBTModelInput
    
    def _run(self, sql_content: str, optimization_goals: List[str] = None) -> str:
        """Suggest optimizations"""
        if optimization_goals is None:
            optimization_goals = ["readability", "performance"]
        
        suggestions = {
            "readability": [],
            "performance": [],
            "maintainability": []
        }
        
        # Readability suggestions
        if "readability" in optimization_goals:
            if sql_content.count('\n') < 5:
                suggestions["readability"].append(
                    "Add line breaks to improve readability"
                )
            if 'AS (' in sql_content and sql_content.count('AS (') > 3:
                suggestions["readability"].append(
                    "Consider breaking into multiple models - too many CTEs"
                )
            if len(sql_content) > 2000:
                suggestions["readability"].append(
                    "Model is quite long - consider splitting into staging + mart models"
                )
        
        # Performance suggestions
        if "performance" in optimization_goals:
            if 'SELECT *' in sql_content:
                suggestions["performance"].append(
                    "Replace SELECT * with explicit column list to reduce data transfer"
                )
            if 'DISTINCT' in sql_content.upper():
                suggestions["performance"].append(
                    "DISTINCT can be expensive - ensure it's necessary or use GROUP BY"
                )
            if sql_content.upper().count('JOIN') > 3:
                suggestions["performance"].append(
                    "Multiple JOINs detected - consider materializing intermediate results"
                )
            if "materialized='view'" in sql_content:
                suggestions["performance"].append(
                    "Consider 'table' or 'incremental' materialization for frequently queried models"
                )
        
        # Maintainability suggestions
        if "maintainability" in optimization_goals:
            if '-- ' not in sql_content:
                suggestions["maintainability"].append(
                    "Add comments to explain complex logic"
                )
            if 'description=' not in sql_content.lower():
                suggestions["maintainability"].append(
                    "Add model description in config block"
                )
            hardcoded_values = []
            for word in ["'ACTIVE'", "'COMPLETED'", "'YES'", "'NO'"]:
                if word in sql_content:
                    hardcoded_values.append(word)
            if hardcoded_values:
                suggestions["maintainability"].append(
                    f"Consider using dbt variables for hardcoded values: {hardcoded_values}"
                )
        
        return json.dumps({
            "optimization_goals": optimization_goals,
            "suggestions": suggestions,
            "total_suggestions": sum(len(v) for v in suggestions.values())
        }, indent=2)


def get_all_tools(dsx_content: bytes = None) -> List[BaseTool]:
    """Get all agent tools, optionally with DSX content pre-loaded"""
    
    analyze_tool = AnalyzeDSXTool()
    translate_tool = TranslateExpressionTool()
    generate_tool = GenerateDBTModelTool()
    validate_tool = ValidateDBTModelTool()
    optimize_tool = OptimizeDBTModelTool()
    
    if dsx_content:
        generate_tool.set_dsx_content(dsx_content)
    
    return [analyze_tool, translate_tool, generate_tool, validate_tool, optimize_tool]
