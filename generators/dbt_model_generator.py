"""
DBT Model Generator

Generates DBT model SQL files from parsed DataStage job structures.
Creates models with proper Jinja templating for DBT Core with PostgreSQL.
"""
from typing import List, Dict, Optional, Tuple
from jinja2 import Template

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.datastage_models import DSJob, DSStage, DSLink, DSColumn
from models.dbt_models import DBTModel, DBTColumn, DBTProject
from parsers.expression_parser import ExpressionTranslator


class DBTModelGenerator:
    """
    Generates DBT model SQL files from DataStage job structures
    """
    
    def __init__(self, target_schema: str = "public"):
        self.target_schema = target_schema
        self.expression_translator = ExpressionTranslator()
        
        # Template for DBT model
        self.model_template = Template('''{{ config_block }}

{%- if description %}
-- {{ description }}
{%- endif %}

{%- for cte in ctes %}
{{ cte }}
{%- endfor %}

{{ final_select }}
''')
        self.override_model_name: Optional[str] = None
        # Track which stages are sources vs targets
        self.source_stage_names: set = set()
        self.target_stage_names: set = set()
    
    def generate(self, job: DSJob, model_name: str = None) -> DBTProject:
        """
        Generate DBT models from a DataStage job
        
        Args:
            job: Parsed DataStage job
            model_name: Optional override for the model name (from input filename)
            
        Returns:
            DBTProject containing all generated models
        """
        # Store the override model name
        self.override_model_name = model_name
        
        # Identify source and target stages
        self._identify_source_target_stages(job)
        
        project_name = model_name if model_name else self._sanitize_name(job.name)
        project = DBTProject(name=project_name)
        
        # Analyze job structure and generate appropriate models
        models = self._generate_models_from_job(job)
        
        for model in models:
            project.models.append(model)
        
        return project
    
    def _identify_source_target_stages(self, job: DSJob):
        """Identify which stages are sources (input) and targets (output)"""
        self.source_stage_names = set()
        self.target_stage_names = set()
        self.target_schema_from_dsx = None  # Store schema from target stage
        self.target_table_from_dsx = None   # Store table name from target stage
        
        # Stages that feed into other stages are sources
        # Stages that receive from other stages but don't feed anywhere are targets
        feeds_into = set()
        receives_from = set()
        
        for link in job.links:
            feeds_into.add(link.source_stage)
            receives_from.add(link.target_stage)
        
        for stage in job.stages:
            # Source stages: either DB connectors at start, or stages that only feed (no input)
            if stage.name in feeds_into and stage.name not in receives_from:
                self.source_stage_names.add(stage.name)
            # Target stages: stages that only receive (no output)
            elif stage.name in receives_from and stage.name not in feeds_into:
                self.target_stage_names.add(stage.name)
                # Extract schema from target stage
                target_schema = stage.schema_name or stage.properties.get('Schema')
                target_table = stage.table_name or stage.properties.get('TableName')
                if target_schema:
                    self.target_schema_from_dsx = target_schema
                if target_table:
                    self.target_table_from_dsx = target_table
            # Also mark DB connectors without outputs as targets
            elif stage.stage_type in ('Database', 'SequentialFile', 'DataSet'):
                if stage.name not in feeds_into:
                    self.target_stage_names.add(stage.name)
                    # Extract schema from target stage
                    target_schema = stage.schema_name or stage.properties.get('Schema')
                    target_table = stage.table_name or stage.properties.get('TableName')
                    if target_schema:
                        self.target_schema_from_dsx = target_schema
                    if target_table:
                        self.target_table_from_dsx = target_table
                elif stage.name not in receives_from:
                    self.source_stage_names.add(stage.name)
    
    def _generate_models_from_job(self, job: DSJob) -> List[DBTModel]:
        """Generate DBT models based on job structure"""
        models = []
        
        # Get source stages and target stages
        source_stages = job.get_source_stages()
        target_stages = job.get_target_stages()
        
        # If job is simple (few stages), generate single model
        if len(job.stages) <= 5:
            model = self._generate_single_model(job)
            if model:
                models.append(model)
        else:
            # For complex jobs, generate multiple models
            models.extend(self._generate_layered_models(job))
        
        return models
    
    def _generate_single_model(self, job: DSJob) -> Optional[DBTModel]:
        """Generate a single DBT model for the entire job"""
        # Use override model name if provided, otherwise use job name
        model_name = self.override_model_name if self.override_model_name else self._sanitize_name(job.name)
        
        model = DBTModel(
            name=model_name,
            description=f"Generated from DataStage job: {job.name}",
            materialized="table",
            schema_name=self.target_schema
        )
        
        # Build CTEs from stages
        ctes = []
        source_refs = []
        columns = []
        
        # Process stages in order
        processed_stages = set()
        stage_order = self._determine_stage_order(job)
        
        for stage in stage_order:
            if stage.name in processed_stages:
                continue
            processed_stages.add(stage.name)
            
            cte = self._stage_to_cte(stage, job)
            if cte:
                ctes.append(cte)
            
            # Track sources
            if stage.stage_type in ('SequentialFile', 'Database', 'DataSet'):
                source_info = self._extract_source_info(stage)
                if source_info:
                    source_refs.append(source_info)
            
            # Collect columns
            for col in stage.columns:
                if col.name not in [c.name for c in columns]:
                    columns.append(DBTColumn(
                        name=col.name,
                        data_type=col.sql_type,
                        description=col.description
                    ))
        
        # Build SQL content
        model.sql_content = self._build_model_sql(
            model_name=model_name,
            description=model.description,
            ctes=ctes,
            columns=columns,
            source_refs=source_refs,
            job=job
        )
        model.columns = columns
        model.sources = source_refs
        
        return model
    
    def _generate_layered_models(self, job: DSJob) -> List[DBTModel]:
        """Generate multiple models for complex jobs"""
        models = []
        
        # Staging model for sources
        staging_model = self._generate_staging_model(job)
        if staging_model:
            models.append(staging_model)
        
        # Main transformation model
        main_model = self._generate_main_model(job, staging_model)
        if main_model:
            models.append(main_model)
        
        return models
    
    def _generate_staging_model(self, job: DSJob) -> Optional[DBTModel]:
        """Generate staging model for source data"""
        source_stages = [s for s in job.stages 
                        if s.stage_type in ('SequentialFile', 'Database', 'DataSet')]
        
        if not source_stages:
            return None
        
        # Use override model name if provided, otherwise use job name
        base_name = self.override_model_name if self.override_model_name else self._sanitize_name(job.name)
        model_name = f"stg_{base_name}"
        
        model = DBTModel(
            name=model_name,
            description=f"Staging model for {job.name}",
            materialized="view",
            schema_name=self.target_schema,
            tags=["staging"]
        )
        
        # Build staging SQL
        source_selects = []
        columns = []
        
        for stage in source_stages:
            source_info = self._extract_source_info(stage)
            if source_info:
                model.sources.append(source_info)
                
                # Build SELECT for this source
                col_list = [c.name for c in stage.columns] or ['*']
                source_ref = self._build_source_reference(source_info)
                source_selects.append(f"SELECT {', '.join(col_list)} FROM {source_ref}")
                
                for col in stage.columns:
                    if col.name not in [c.name for c in columns]:
                        columns.append(DBTColumn(
                            name=col.name,
                            data_type=col.sql_type
                        ))
        
        # Combine sources (UNION ALL if multiple)
        if len(source_selects) > 1:
            sql_body = "\n\nUNION ALL\n\n".join(source_selects)
        elif source_selects:
            sql_body = source_selects[0]
        else:
            sql_body = "SELECT 1 AS placeholder"
        
        model.sql_content = self._build_simple_model_sql(
            model_name=model_name,
            description=model.description,
            sql_body=sql_body,
            materialized="view"
        )
        model.columns = columns
        
        return model
    
    def _generate_main_model(self, job: DSJob, staging_model: Optional[DBTModel]) -> Optional[DBTModel]:
        """Generate main transformation model"""
        # Use override model name if provided, otherwise use job name
        model_name = self.override_model_name if self.override_model_name else self._sanitize_name(job.name)
        
        model = DBTModel(
            name=model_name,
            description=f"Main transformation model for {job.name}",
            materialized="table",
            schema_name=self.target_schema
        )
        
        # Build CTEs from transformation stages
        ctes = []
        columns = []
        
        # Reference staging model if exists
        if staging_model:
            model.refs.append(staging_model.name)
            ctes.append(f"source_data AS (\n    SELECT *\n    FROM {{{{ ref('{staging_model.name}') }}}}\n)")
        
        # Process transformation stages
        transform_stages = [s for s in job.stages 
                          if s.stage_type not in ('SequentialFile', 'Database', 'DataSet')]
        
        for stage in transform_stages:
            cte = self._stage_to_cte(stage, job, has_staging=staging_model is not None)
            if cte:
                ctes.append(cte)
            
            for col in stage.columns:
                if col.name not in [c.name for c in columns]:
                    columns.append(DBTColumn(
                        name=col.name,
                        data_type=col.sql_type
                    ))
        
        model.sql_content = self._build_model_sql(
            model_name=model_name,
            description=model.description,
            ctes=ctes,
            columns=columns,
            source_refs=[],
            job=job
        )
        model.columns = columns
        
        return model
    
    def _stage_to_cte(self, stage: DSStage, job: DSJob, has_staging: bool = False) -> Optional[str]:
        """Convert a DataStage stage to a CTE"""
        cte_name = self._sanitize_name(stage.name)
        
        # Skip target stages - they represent the output, not a transformation step
        if stage.name in self.target_stage_names:
            return None
        
        if stage.stage_type == 'Transformer':
            return self._transformer_to_cte(stage, job, cte_name, has_staging)
        elif stage.stage_type == 'Join':
            return self._join_to_cte(stage, job, cte_name)
        elif stage.stage_type == 'Lookup':
            return self._lookup_to_cte(stage, job, cte_name)
        elif stage.stage_type == 'Filter':
            return self._filter_to_cte(stage, job, cte_name)
        elif stage.stage_type == 'Aggregator':
            return self._aggregator_to_cte(stage, job, cte_name)
        elif stage.stage_type == 'Sort':
            return self._sort_to_cte(stage, job, cte_name)
        elif stage.stage_type == 'Funnel':
            return self._funnel_to_cte(stage, job, cte_name)
        elif stage.stage_type == 'RemoveDuplicates':
            return self._remove_duplicates_to_cte(stage, job, cte_name)
        elif stage.stage_type in ('SequentialFile', 'Database', 'DataSet'):
            # Only include source stages, not target stages
            if stage.name in self.source_stage_names:
                return self._source_to_cte(stage, job, cte_name)
        
        return None
    
    def _transformer_to_cte(self, stage: DSStage, job: DSJob, cte_name: str, has_staging: bool = False) -> str:
        """Convert Transformer stage to CTE with full transformation logic"""
        # Get input reference
        input_ref = self._get_input_reference(stage, job, has_staging)
        
        # Build column expressions with proper transformations
        column_exprs = []
        processed_cols = set()
        
        # First, process derivations from stage properties (derivation_colname format)
        for prop_name, prop_value in stage.properties.items():
            if prop_name.startswith('derivation_'):
                col_name = prop_name[len('derivation_'):]
                if col_name not in processed_cols:
                    # Translate the DataStage expression to SQL
                    sql_expr = self.expression_translator.translate(prop_value)
                    # If expression equals column name, just use the column
                    if sql_expr.strip().lower() == col_name.lower():
                        column_exprs.append(f"{col_name}")
                    else:
                        # Add inline comment explaining the transformation
                        comment = self._generate_transformation_comment(prop_value, sql_expr)
                        column_exprs.append(f"{sql_expr} AS {col_name}{comment}")
                    processed_cols.add(col_name)
        
        # Then process columns that have derivations
        for col in stage.columns:
            if col.name in processed_cols:
                continue
            
            derivation_key = f'derivation_{col.name}'
            if derivation_key in stage.properties:
                original_expr = stage.properties[derivation_key]
                expr = self.expression_translator.translate(original_expr)
                if expr.strip().lower() != col.name.lower():
                    comment = self._generate_transformation_comment(original_expr, expr)
                    column_exprs.append(f"{expr} AS {col.name}{comment}")
                else:
                    column_exprs.append(f"{col.name}")
            elif col.derivation:
                original_expr = col.derivation
                expr = self.expression_translator.translate(original_expr)
                if expr.strip().lower() != col.name.lower():
                    comment = self._generate_transformation_comment(original_expr, expr)
                    column_exprs.append(f"{expr} AS {col.name}{comment}")
                else:
                    column_exprs.append(f"{col.name}")
            else:
                # No derivation, just pass through
                column_exprs.append(f"{col.name}")
            processed_cols.add(col.name)
        
        if not column_exprs:
            column_exprs = ["*"]
        
        # Join with commas - handle inline comments properly
        # Put comma after expression but before comment
        formatted_cols = []
        for i, col_expr in enumerate(column_exprs):
            # Split expression and comment
            if '  --' in col_expr:
                expr_part, comment_part = col_expr.split('  --', 1)
                comment_part = '  -- ' + comment_part.strip()
            else:
                expr_part = col_expr
                comment_part = ''
            
            # Add comma for all but last
            if i < len(column_exprs) - 1:
                formatted_cols.append(f"{expr_part},{comment_part}")
            else:
                formatted_cols.append(f"{expr_part}{comment_part}")
        
        columns_sql = "\n        ".join(formatted_cols)
        
        return f"""{cte_name} AS (
    SELECT
        {columns_sql}
    FROM {input_ref}
)"""
    
    def _join_to_cte(self, stage: DSStage, job: DSJob, cte_name: str) -> str:
        """Convert Join stage to CTE with explicit columns"""
        # Get input links and their source stages
        input_refs = []
        input_stages = []
        for link_name in stage.input_links:
            link = job.get_link_by_name(link_name)
            if link:
                source_stage = job.get_stage_by_name(link.source_stage)
                if source_stage:
                    input_refs.append(self._sanitize_name(source_stage.name))
                    input_stages.append(source_stage)
        
        if len(input_refs) < 2:
            input_refs = ['source_data', 'lookup_data']
        
        # Determine join type
        join_type = stage.join_type or stage.properties.get('JoinType', 'Inner')
        join_type_sql = {
            'Inner': 'INNER JOIN',
            'Left': 'LEFT OUTER JOIN',
            'Right': 'RIGHT OUTER JOIN',
            'Full': 'FULL OUTER JOIN',
            'LeftOuter': 'LEFT OUTER JOIN',
            'RightOuter': 'RIGHT OUTER JOIN',
            'FullOuter': 'FULL OUTER JOIN',
        }.get(join_type, 'LEFT OUTER JOIN')
        
        # Build join condition from join keys
        join_keys = stage.join_keys or stage.properties.get('JoinKeys', '').split(',')
        join_keys = [k.strip() for k in join_keys if k.strip()]
        if not join_keys:
            join_keys = ['id']
        
        join_conditions = [f"{input_refs[0]}.{key} = {input_refs[1]}.{key}" for key in join_keys]
        join_condition = " AND ".join(join_conditions)
        
        # Build explicit column list from output columns
        columns = []
        if stage.columns:
            # Determine which columns come from which input
            left_cols = set()
            right_cols = set()
            if len(input_stages) >= 2:
                left_cols = {c.name for c in input_stages[0].columns}
                right_cols = {c.name for c in input_stages[1].columns}
            
            for col in stage.columns:
                # Try to qualify column with table alias
                if col.name in left_cols and col.name not in right_cols:
                    columns.append(f"{input_refs[0]}.{col.name}")
                elif col.name in right_cols and col.name not in left_cols:
                    columns.append(f"{input_refs[1]}.{col.name}")
                elif col.name in join_keys:
                    # For join keys, prefer left side
                    columns.append(f"{input_refs[0]}.{col.name}")
                else:
                    # Default to unqualified (may need COALESCE for outer joins)
                    columns.append(f"{col.name}")
            columns_sql = ",\n        ".join(columns)
        else:
            columns_sql = "*"
        
        return f"""{cte_name} AS (
    SELECT
        {columns_sql}
    FROM {input_refs[0]}
    {join_type_sql} {input_refs[1]}
        ON {join_condition}
)"""
    
    def _lookup_to_cte(self, stage: DSStage, job: DSJob, cte_name: str) -> str:
        """Convert Lookup stage to CTE (LEFT JOIN)"""
        input_refs = []
        for link_name in stage.input_links:
            link = job.get_link_by_name(link_name)
            if link:
                source_stage = job.get_stage_by_name(link.source_stage)
                if source_stage:
                    input_refs.append(self._sanitize_name(source_stage.name))
        
        if len(input_refs) < 2:
            input_refs = ['source_data', 'lookup_data']
        
        join_keys = stage.join_keys or ['id']
        join_conditions = [f"{input_refs[0]}.{key} = {input_refs[1]}.{key}" for key in join_keys]
        join_condition = " AND ".join(join_conditions)
        
        columns = ["    *"] if not stage.columns else [f"    {col.name}" for col in stage.columns]
        
        return f"""{cte_name} AS (
    SELECT
{chr(10).join(columns)}
    FROM {input_refs[0]}
    LEFT JOIN {input_refs[1]}
        ON {join_condition}
)"""
    
    def _filter_to_cte(self, stage: DSStage, job: DSJob, cte_name: str) -> str:
        """Convert Filter stage to CTE with WHERE clause"""
        input_ref = self._get_input_reference(stage, job)
        
        # Translate filter condition
        condition = stage.filter_condition or stage.properties.get('Where', '1=1')
        sql_condition = self.expression_translator.translate_filter_condition(condition)
        
        columns = ["    *"] if not stage.columns else [f"    {col.name}" for col in stage.columns]
        
        return f"""{cte_name} AS (
    SELECT
{chr(10).join(columns)}
    FROM {input_ref}
    WHERE {sql_condition}
)"""
    
    def _aggregator_to_cte(self, stage: DSStage, job: DSJob, cte_name: str) -> str:
        """Convert Aggregator stage to CTE with GROUP BY"""
        input_ref = self._get_input_reference(stage, job)
        
        # Group by columns
        group_cols = stage.group_by_columns or []
        
        # Build SELECT with aggregations
        select_cols = []
        
        # Add group by columns
        for col in group_cols:
            select_cols.append(f"    {col}")
        
        # Add aggregated columns
        for col in stage.columns:
            if col.name in group_cols:
                continue
            
            agg_func = stage.aggregations.get(col.name, 'SUM')
            if col.derivation:
                # Parse aggregation from derivation
                agg_expr = self.expression_translator.translate_aggregation(agg_func, col.name)
            else:
                agg_expr = self.expression_translator.translate_aggregation(agg_func, col.name)
            
            select_cols.append(f"    {agg_expr} AS {col.name}")
        
        if not select_cols:
            select_cols = ["    *"]
        
        group_by_clause = ""
        if group_cols:
            group_by_clause = f"\n    GROUP BY {', '.join(group_cols)}"
        
        return f"""{cte_name} AS (
    SELECT
{chr(10).join(select_cols)}
    FROM {input_ref}{group_by_clause}
)"""
    
    def _sort_to_cte(self, stage: DSStage, job: DSJob, cte_name: str) -> str:
        """Convert Sort stage to CTE with ORDER BY"""
        input_ref = self._get_input_reference(stage, job)
        
        sort_cols = stage.sort_columns or ['id']
        order = stage.sort_order or 'ASC'
        
        order_clause = ", ".join([f"{col} {order}" for col in sort_cols])
        
        return f"""{cte_name} AS (
    SELECT *
    FROM {input_ref}
    ORDER BY {order_clause}
)"""
    
    def _funnel_to_cte(self, stage: DSStage, job: DSJob, cte_name: str) -> str:
        """Convert Funnel (Union) stage to CTE"""
        input_refs = []
        for link_name in stage.input_links:
            link = job.get_link_by_name(link_name)
            if link:
                source_stage = job.get_stage_by_name(link.source_stage)
                if source_stage:
                    input_refs.append(self._sanitize_name(source_stage.name))
        
        if not input_refs:
            input_refs = ['source_data']
        
        unions = [f"SELECT * FROM {ref}" for ref in input_refs]
        union_sql = "\n    UNION ALL\n    ".join(unions)
        
        return f"""{cte_name} AS (
    {union_sql}
)"""
    
    def _remove_duplicates_to_cte(self, stage: DSStage, job: DSJob, cte_name: str) -> str:
        """Convert Remove Duplicates stage to CTE with DISTINCT or ROW_NUMBER"""
        input_ref = self._get_input_reference(stage, job)
        
        # Use DISTINCT for simple case
        columns = ["    *"] if not stage.columns else [f"    {col.name}" for col in stage.columns]
        
        return f"""{cte_name} AS (
    SELECT DISTINCT
{chr(10).join(columns)}
    FROM {input_ref}
)"""
    
    def _source_to_cte(self, stage: DSStage, job: DSJob, cte_name: str) -> str:
        """Convert source stage to CTE with source reference and explicit columns"""
        source_info = self._extract_source_info(stage)
        
        if source_info:
            source_ref = self._build_source_reference(source_info)
        else:
            source_ref = f"{{{{ source('raw', '{cte_name}') }}}}"
        
        # Use explicit columns if available
        if stage.columns:
            columns = [col.name for col in stage.columns]
            columns_sql = ",\n        ".join(columns)
        else:
            columns_sql = "*"
        
        return f"""{cte_name} AS (
    SELECT
        {columns_sql}
    FROM {source_ref}
)"""
    
    def _get_input_reference(self, stage: DSStage, job: DSJob, has_staging: bool = False) -> str:
        """Get the input reference for a stage"""
        if stage.input_links:
            link_name = stage.input_links[0]
            link = job.get_link_by_name(link_name)
            if link:
                source_stage = job.get_stage_by_name(link.source_stage)
                if source_stage:
                    return self._sanitize_name(source_stage.name)
        
        return "source_data" if has_staging else "{{ source('raw', 'source_table') }}"
    
    def _extract_source_info(self, stage: DSStage) -> Optional[Dict[str, str]]:
        """Extract source table information from a stage"""
        schema = stage.schema_name or stage.properties.get('Schema', 'raw')
        table = stage.table_name or stage.properties.get('TableName', '')
        
        if not table:
            # Try to extract from file path
            file_path = stage.file_path or stage.properties.get('File', '')
            if file_path:
                # Use filename as table name
                import os
                table = os.path.splitext(os.path.basename(file_path))[0]
        
        if not table:
            table = self._sanitize_name(stage.name)
        
        return {'schema': schema, 'table': table}
    
    def _build_source_reference(self, source_info: Dict[str, str]) -> str:
        """Build a DBT source reference"""
        return f"{{{{ source('{source_info['schema']}', '{source_info['table']}') }}}}"
    
    def _build_model_sql(
        self,
        model_name: str,
        description: str,
        ctes: List[str],
        columns: List[DBTColumn],
        source_refs: List[Dict[str, str]],
        job: DSJob
    ) -> str:
        """Build the complete model SQL with proper transformations"""
        # Config block with tags
        tags = self._generate_tags(job)
        tags_str = ", ".join([f"'{t}'" for t in tags])
        
        # Use schema from target stage if available, otherwise use default
        effective_schema = self.target_schema_from_dsx or self.target_schema
        
        config_block = f"""{{{{ config(
    materialized='table',
    schema='{effective_schema}',
    tags=[{tags_str}]
) }}}}"""
        
        # CTE section
        if ctes:
            cte_section = "WITH " + ",\n\n".join(ctes)
        else:
            cte_section = ""
        
        # Final SELECT - use the last CTE (which should be the final transformation)
        # and output explicit columns if available
        if ctes:
            # Reference the last CTE
            last_cte_name = ctes[-1].split(' AS (')[0].strip()
            
            # Build explicit column list if we have column definitions
            if columns:
                col_list = ",\n    ".join([c.name for c in columns])
                final_select = f"SELECT\n    {col_list}\nFROM {last_cte_name}"
            else:
                final_select = f"SELECT * FROM {last_cte_name}"
        else:
            final_select = "SELECT 1 AS placeholder"
        
        # Build complete SQL
        parts = [config_block]
        
        if description:
            parts.append(f"\n-- {description}")
        
        if cte_section:
            parts.append(f"\n{cte_section}")
        
        parts.append(f"\n{final_select}")
        
        return "\n".join(parts)
    
    def _generate_tags(self, job: DSJob) -> List[str]:
        """Generate meaningful tags based on job content and description"""
        tags = []
        
        # Extract meaningful tags from job name
        job_name_lower = job.name.lower()
        
        # Domain-specific tags from job name
        domain_keywords = {
            'customer': 'customer',
            'order': 'orders', 
            'product': 'products',
            'sales': 'sales',
            'inventory': 'inventory',
            'employee': 'employees',
            'transaction': 'transactions',
            'invoice': 'invoices',
            'payment': 'payments',
            'account': 'accounts'
        }
        
        for keyword, tag in domain_keywords.items():
            if keyword in job_name_lower:
                tags.append(tag)
        
        # Add target schema as tag if available
        if self.target_schema_from_dsx:
            tags.append(self.target_schema_from_dsx)
        
        # Add processing type tags
        stage_types = {s.stage_type for s in job.stages}
        
        if 'Join' in stage_types or 'Lookup' in stage_types:
            tags.append('denormalized')
        if 'Aggregator' in stage_types:
            tags.append('aggregation')
        
        # Check for SCD patterns
        has_scd = any('scd' in s.name.lower() for s in job.stages)
        if has_scd:
            if 'scd2' in job_name_lower:
                tags.append('scd2')
            elif 'scd1' in job_name_lower:
                tags.append('scd1')
            else:
                tags.append('scd')
        
        # Ensure we have at least some tags
        if not tags:
            tags.append('generated')
        
        return tags
    
    def _generate_transformation_comment(self, original_expr: str, sql_expr: str) -> str:
        """Generate an inline comment explaining the transformation"""
        original_lower = original_expr.lower().strip()
        
        # Map of common DataStage functions to explanations
        transformation_comments = {
            'trim': '-- Remove leading/trailing spaces',
            'downcase': '-- Convert to lowercase',
            'upcase': '-- Convert to uppercase',
            'nulltovalue': '-- Handle NULL values',
            'nulltoempty': '-- Replace NULL with empty string',
            'nulltozero': '-- Replace NULL with zero',
            'round': '-- Round to decimal places',
            'trunc': '-- Truncate decimal places',
            'abs': '-- Get absolute value',
            'left': '-- Extract left characters',
            'right': '-- Extract right characters',
            'len': '-- Get string length',
            'convert': '-- Convert data type',
            'isnull': '-- Check for NULL',
            'if ': '-- Conditional transformation',
            'then': '-- Conditional transformation',
        }
        
        for func_pattern, comment in transformation_comments.items():
            if func_pattern in original_lower:
                return f'  {comment}'
        
        # Check for CASE WHEN pattern in output
        if 'CASE WHEN' in sql_expr.upper():
            return '  -- Conditional logic'
        
        # Check for COALESCE pattern
        if 'COALESCE' in sql_expr.upper():
            return '  -- Handle NULL values'
        
        return ''
    
    def _build_simple_model_sql(
        self,
        model_name: str,
        description: str,
        sql_body: str,
        materialized: str = "table"
    ) -> str:
        """Build a simple model SQL without CTEs"""
        config_block = f"""{{{{ config(
    materialized='{materialized}',
    schema='{self.target_schema}'
) }}}}"""
        
        parts = [config_block]
        
        if description:
            parts.append(f"\n-- {description}")
        
        parts.append(f"\n{sql_body}")
        
        return "\n".join(parts)
    
    def _determine_stage_order(self, job: DSJob) -> List[DSStage]:
        """Determine processing order of stages based on dependencies"""
        # Simple topological sort
        processed = set()
        order = []
        
        def process_stage(stage: DSStage):
            if stage.name in processed:
                return
            
            # Process dependencies first
            for link_name in stage.input_links:
                link = job.get_link_by_name(link_name)
                if link:
                    source_stage = job.get_stage_by_name(link.source_stage)
                    if source_stage:
                        process_stage(source_stage)
            
            processed.add(stage.name)
            order.append(stage)
        
        # Start with stages that have no inputs
        for stage in job.stages:
            if not stage.input_links:
                process_stage(stage)
        
        # Then process remaining stages
        for stage in job.stages:
            process_stage(stage)
        
        return order
    
    def _sanitize_name(self, name: str) -> str:
        """Sanitize name for use in SQL/DBT"""
        import re
        # Replace non-alphanumeric with underscore
        sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', name)
        # Ensure doesn't start with number
        if sanitized and sanitized[0].isdigit():
            sanitized = 'n_' + sanitized
        # Lowercase
        return sanitized.lower()


def generate_dbt_model(job: DSJob, target_schema: str = "public") -> DBTProject:
    """
    Convenience function to generate DBT models from a DataStage job
    
    Args:
        job: Parsed DataStage job
        target_schema: Target database schema
        
    Returns:
        DBTProject with generated models
    """
    generator = DBTModelGenerator(target_schema)
    return generator.generate(job)
