"""
Pydantic models for DBT structures
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class DBTColumn(BaseModel):
    """Represents a column in a DBT model"""
    name: str
    description: Optional[str] = None
    data_type: Optional[str] = None
    tests: List[str] = Field(default_factory=list)  # unique, not_null, etc.


class DBTSource(BaseModel):
    """Represents a DBT source definition"""
    name: str
    schema_name: str = "public"
    tables: List[Dict[str, Any]] = Field(default_factory=list)


class DBTModel(BaseModel):
    """Represents a DBT model"""
    name: str
    description: Optional[str] = None
    materialized: str = "view"  # table, view, incremental, ephemeral
    schema_name: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    columns: List[DBTColumn] = Field(default_factory=list)
    sql_content: str = ""
    
    # Source references
    sources: List[Dict[str, str]] = Field(default_factory=list)  # [{schema: x, table: y}]
    refs: List[str] = Field(default_factory=list)  # List of model references


class DBTProject(BaseModel):
    """Represents a collection of DBT models from a conversion"""
    name: str
    models: List[DBTModel] = Field(default_factory=list)
    sources: List[DBTSource] = Field(default_factory=list)
    macros: List[str] = Field(default_factory=list)
