"""
Pydantic models for DataStage job structures
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class DSColumn(BaseModel):
    """Represents a column/field in DataStage"""
    name: str
    sql_type: str = "VARCHAR"
    length: Optional[int] = None
    scale: Optional[int] = None
    nullable: bool = True
    description: Optional[str] = None
    derivation: Optional[str] = None  # Expression for derived columns


class DSLink(BaseModel):
    """Represents a link (data flow) between stages"""
    name: str
    source_stage: str
    target_stage: str
    columns: List[DSColumn] = Field(default_factory=list)


class DSStage(BaseModel):
    """Represents a DataStage stage"""
    name: str
    stage_type: str  # Transformer, Join, Filter, Aggregator, etc.
    input_links: List[str] = Field(default_factory=list)
    output_links: List[str] = Field(default_factory=list)
    properties: Dict[str, Any] = Field(default_factory=dict)
    columns: List[DSColumn] = Field(default_factory=list)
    
    # Stage-specific properties
    join_type: Optional[str] = None  # For Join stages
    join_keys: List[str] = Field(default_factory=list)
    filter_condition: Optional[str] = None  # For Filter stages
    group_by_columns: List[str] = Field(default_factory=list)  # For Aggregator
    aggregations: Dict[str, str] = Field(default_factory=dict)  # column: agg_function
    sort_columns: List[str] = Field(default_factory=list)  # For Sort stages
    sort_order: str = "ASC"
    
    # Source/Target properties
    table_name: Optional[str] = None
    schema_name: Optional[str] = None
    file_path: Optional[str] = None


class DSJob(BaseModel):
    """Represents a complete DataStage job"""
    name: str
    description: Optional[str] = None
    job_type: str = "Parallel"  # Parallel or Server
    stages: List[DSStage] = Field(default_factory=list)
    links: List[DSLink] = Field(default_factory=list)
    parameters: Dict[str, str] = Field(default_factory=dict)
    
    def get_stage_by_name(self, name: str) -> Optional[DSStage]:
        """Get a stage by its name"""
        for stage in self.stages:
            if stage.name == name:
                return stage
        return None
    
    def get_source_stages(self) -> List[DSStage]:
        """Get all source stages (stages with no input links)"""
        return [s for s in self.stages if not s.input_links]
    
    def get_target_stages(self) -> List[DSStage]:
        """Get all target stages (stages with no output links)"""
        return [s for s in self.stages if not s.output_links]
    
    def get_link_by_name(self, name: str) -> Optional[DSLink]:
        """Get a link by its name"""
        for link in self.links:
            if link.name == name:
                return link
        return None
