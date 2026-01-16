"""
DBT Schema YAML Generator

Generates schema.yml files for DBT models including:
- Source definitions
- Model documentation
- Column descriptions and tests
"""
from typing import List, Dict, Optional
import yaml

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.dbt_models import DBTModel, DBTColumn, DBTSource, DBTProject


class SchemaGenerator:
    """
    Generates schema.yml content for DBT projects
    """
    
    def __init__(self):
        pass
    
    def generate(self, project: DBTProject) -> str:
        """
        Generate schema.yml content for a DBT project
        
        Args:
            project: DBTProject with models and sources
            
        Returns:
            YAML string content for schema.yml
        """
        schema_dict = {
            'version': 2
        }
        
        # Generate sources section
        sources = self._generate_sources_section(project)
        if sources:
            schema_dict['sources'] = sources
        
        # Generate models section
        models = self._generate_models_section(project)
        if models:
            schema_dict['models'] = models
        
        # Convert to YAML with proper formatting
        yaml_content = yaml.dump(
            schema_dict,
            default_flow_style=False,
            sort_keys=False,
            allow_unicode=True,
            indent=2
        )
        
        return yaml_content
    
    def _generate_sources_section(self, project: DBTProject) -> List[Dict]:
        """Generate the sources section of schema.yml"""
        sources = []
        
        # Collect all unique sources from models
        source_map: Dict[str, Dict] = {}
        
        for model in project.models:
            for source_ref in model.sources:
                schema = source_ref.get('schema', 'raw')
                table = source_ref.get('table', '')
                
                if not table:
                    continue
                
                if schema not in source_map:
                    source_map[schema] = {
                        'name': schema,
                        'description': f'Source schema: {schema}',
                        'tables': []
                    }
                
                # Check if table already exists
                existing_tables = [t['name'] for t in source_map[schema]['tables']]
                if table not in existing_tables:
                    table_def = {
                        'name': table,
                        'description': f'Source table: {table}'
                    }
                    source_map[schema]['tables'].append(table_def)
        
        # Add any explicitly defined sources
        for source in project.sources:
            if source.name not in source_map:
                source_map[source.name] = {
                    'name': source.name,
                    'schema': source.schema_name,
                    'description': f'Source: {source.name}',
                    'tables': source.tables
                }
        
        sources = list(source_map.values())
        return sources
    
    def _generate_models_section(self, project: DBTProject) -> List[Dict]:
        """Generate the models section of schema.yml"""
        models = []
        
        for model in project.models:
            model_def = {
                'name': model.name,
                'description': model.description or f'DBT model: {model.name}'
            }
            
            # Add columns with tests
            if model.columns:
                columns = []
                for col in model.columns:
                    col_def = {
                        'name': col.name
                    }
                    
                    if col.description:
                        col_def['description'] = col.description
                    
                    # Add basic tests
                    tests = self._determine_column_tests(col)
                    if tests:
                        col_def['tests'] = tests
                    
                    columns.append(col_def)
                
                model_def['columns'] = columns
            
            # Add tags if present
            if model.tags:
                model_def['tags'] = model.tags
            
            models.append(model_def)
        
        return models
    
    def _determine_column_tests(self, column: DBTColumn) -> List:
        """Determine appropriate tests for a column"""
        tests = []
        
        # Add tests based on column name patterns
        name_lower = column.name.lower()
        
        # ID columns should be unique and not null
        if name_lower.endswith('_id') or name_lower == 'id':
            tests.append('unique')
            tests.append('not_null')
        
        # Primary key patterns
        elif 'primary' in name_lower or 'pk' in name_lower:
            tests.append('unique')
            tests.append('not_null')
        
        # Required fields
        elif any(keyword in name_lower for keyword in ['required', 'mandatory']):
            tests.append('not_null')
        
        # Add user-specified tests
        if column.tests:
            for test in column.tests:
                if test not in tests:
                    tests.append(test)
        
        return tests
    
    def generate_source_only(self, sources: List[Dict[str, str]]) -> str:
        """
        Generate a sources-only schema.yml
        
        Args:
            sources: List of source dictionaries with 'schema' and 'table' keys
            
        Returns:
            YAML string content
        """
        # Group sources by schema
        source_map: Dict[str, List[str]] = {}
        
        for source in sources:
            schema = source.get('schema', 'raw')
            table = source.get('table', '')
            
            if not table:
                continue
            
            if schema not in source_map:
                source_map[schema] = []
            
            if table not in source_map[schema]:
                source_map[schema].append(table)
        
        # Build YAML structure
        schema_dict = {
            'version': 2,
            'sources': []
        }
        
        for schema_name, tables in source_map.items():
            source_def = {
                'name': schema_name,
                'tables': [{'name': t} for t in tables]
            }
            schema_dict['sources'].append(source_def)
        
        return yaml.dump(
            schema_dict,
            default_flow_style=False,
            sort_keys=False,
            indent=2
        )


def generate_schema_yml(project: DBTProject) -> str:
    """
    Convenience function to generate schema.yml content
    
    Args:
        project: DBTProject with models and sources
        
    Returns:
        YAML string content for schema.yml
    """
    generator = SchemaGenerator()
    return generator.generate(project)
