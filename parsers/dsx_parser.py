"""
DataStage DSX File Parser

Parses IBM DataStage .dsx export files (XML format) and extracts
job structure including stages, links, columns, and transformations.
"""
import re
from typing import List, Optional, Dict, Any, Tuple
from lxml import etree
from io import BytesIO

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.datastage_models import DSJob, DSStage, DSLink, DSColumn


# Mapping of DataStage stage types to simplified names
STAGE_TYPE_MAP = {
    'CTransformerStage': 'Transformer',
    'PxTransformer': 'Transformer',
    'transformer': 'Transformer',
    'PxJoin': 'Join',
    'PxLookup': 'Lookup',
    'PxFilter': 'Filter',
    'PxAggregator': 'Aggregator',
    'PxSort': 'Sort',
    'PxFunnel': 'Funnel',
    'PxRemDup': 'RemoveDuplicates',
    'PxSequentialFile': 'SequentialFile',
    'PxDataSet': 'DataSet',
    'ODBCConnector': 'Database',
    'DB2Connector': 'Database',
    'PxOdbc': 'Database',
    'PxDB2': 'Database',
    'TeradataConnector': 'Database',
    'OracleConnector': 'Database',
    'PxOracle': 'Database',
    'PostgreSQLConnector': 'Database',
}

# DataStage data types to PostgreSQL types mapping
DS_TO_POSTGRES_TYPE_MAP = {
    'VarChar': 'VARCHAR',
    'Char': 'CHAR',
    'NVarChar': 'VARCHAR',
    'NChar': 'CHAR',
    'LongVarChar': 'TEXT',
    'String': 'VARCHAR',
    'Integer': 'INTEGER',
    'SmallInt': 'SMALLINT',
    'BigInt': 'BIGINT',
    'TinyInt': 'SMALLINT',
    'Decimal': 'DECIMAL',
    'Numeric': 'NUMERIC',
    'Float': 'FLOAT',
    'Double': 'DOUBLE PRECISION',
    'Real': 'REAL',
    'Date': 'DATE',
    'Time': 'TIME',
    'Timestamp': 'TIMESTAMP',
    'DateTime': 'TIMESTAMP',
    'Binary': 'BYTEA',
    'VarBinary': 'BYTEA',
    'LongVarBinary': 'BYTEA',
    'Bit': 'BOOLEAN',
    'Boolean': 'BOOLEAN',
}


class DSXParser:
    """Parser for DataStage DSX XML files"""
    
    def __init__(self):
        self.job: Optional[DSJob] = None
        self.stages_dict: Dict[str, DSStage] = {}
        self.links_dict: Dict[str, DSLink] = {}
    
    def parse(self, content: bytes) -> DSJob:
        """
        Parse DSX file content and return a DSJob object
        
        Args:
            content: Raw bytes content of the DSX file
            
        Returns:
            DSJob object representing the parsed job
        """
        # Parse XML
        try:
            # Try to parse as XML
            tree = etree.parse(BytesIO(content))
            root = tree.getroot()
        except etree.XMLSyntaxError:
            # Try to handle as text-based DSX format
            return self._parse_text_format(content.decode('utf-8', errors='ignore'))
        
        # Extract job information
        job_name = self._extract_job_name(root)
        job_type = self._detect_job_type(root)
        
        self.job = DSJob(
            name=job_name,
            job_type=job_type
        )
        
        # Parse stages and links
        self._parse_stages(root)
        self._parse_links(root)
        self._parse_parameters(root)
        
        # Build stage relationships
        self._build_stage_relationships()
        
        return self.job
    
    def _extract_job_name(self, root: etree._Element) -> str:
        """Extract job name from DSX"""
        # Try different patterns for job name
        job_elem = root.find('.//Job')
        if job_elem is not None:
            return job_elem.get('Identifier', 'unnamed_job')
        
        # Try Header/Identifier pattern
        header = root.find('.//Header')
        if header is not None:
            ident = header.find('Identifier')
            if ident is not None and ident.text:
                return ident.text
        
        # Try Record with Category=Job
        for record in root.findall('.//Record'):
            if record.get('Type') == 'Job':
                name = record.get('Identifier')
                if name:
                    return name
        
        return 'unnamed_job'
    
    def _detect_job_type(self, root: etree._Element) -> str:
        """Detect if this is a Parallel or Server job"""
        # Look for parallel job indicators
        text_content = etree.tostring(root, encoding='unicode')
        if 'PxJob' in text_content or 'Parallel' in text_content:
            return 'Parallel'
        return 'Server'
    
    def _parse_stages(self, root: etree._Element):
        """Parse all stages from the DSX"""
        # Find stage records - multiple patterns for different DSX formats
        stage_patterns = [
            './/Record[@Type="CustomStage"]',
            './/Record[@Type="Stage"]', 
            './/Stage',
            './/ContainerView/Stage',
        ]
        
        stages_found = set()
        
        for pattern in stage_patterns:
            for stage_elem in root.findall(pattern):
                stage = self._parse_single_stage(stage_elem)
                if stage and stage.name not in stages_found:
                    stages_found.add(stage.name)
                    self.stages_dict[stage.name] = stage
                    self.job.stages.append(stage)
        
        # Also parse from DSINPUTCOLUMNS/DSOUTPUTCOLUMNS sections
        self._parse_column_sections(root)
    
    def _parse_single_stage(self, stage_elem: etree._Element) -> Optional[DSStage]:
        """Parse a single stage element"""
        name = stage_elem.get('Identifier') or stage_elem.get('Name') or stage_elem.get('name')
        if not name:
            # Try to find name in child elements
            name_elem = stage_elem.find('.//Name')
            if name_elem is not None and name_elem.text:
                name = name_elem.text
        
        if not name:
            return None
        
        # Determine stage type
        stage_type_raw = stage_elem.get('Type') or stage_elem.get('StageType') or 'Unknown'
        
        # Look for stage type in properties
        for prop in stage_elem.findall('.//Property'):
            if prop.get('Name') == 'StageType':
                stage_type_raw = prop.text or stage_type_raw
                break
        
        stage_type = STAGE_TYPE_MAP.get(stage_type_raw, stage_type_raw)
        
        stage = DSStage(
            name=name,
            stage_type=stage_type,
            properties={}
        )
        
        # Parse stage-specific properties
        self._parse_stage_properties(stage_elem, stage)
        
        # Parse columns
        self._parse_stage_columns(stage_elem, stage)
        
        return stage
    
    def _parse_stage_properties(self, stage_elem: etree._Element, stage: DSStage):
        """Parse stage-specific properties"""
        # Extract properties
        for prop in stage_elem.findall('.//Property'):
            prop_name = prop.get('Name', '')
            prop_value = prop.text or ''
            stage.properties[prop_name] = prop_value
            
            # Handle specific properties
            if prop_name == 'JoinType':
                stage.join_type = prop_value
            elif prop_name == 'JoinKeys' or prop_name == 'Keys':
                stage.join_keys = [k.strip() for k in prop_value.split(',') if k.strip()]
            elif prop_name == 'FilterCondition' or prop_name == 'Where':
                stage.filter_condition = prop_value
            elif prop_name == 'GroupByKeys':
                stage.group_by_columns = [k.strip() for k in prop_value.split(',') if k.strip()]
            elif prop_name == 'TableName':
                stage.table_name = prop_value
            elif prop_name == 'Schema' or prop_name == 'SchemaName':
                stage.schema_name = prop_value
        
        # Look for transformer derivations
        for derivation in stage_elem.findall('.//Derivation'):
            col_name = derivation.get('Name', '')
            expression = derivation.text or ''
            if col_name:
                stage.properties[f'derivation_{col_name}'] = expression
    
    def _parse_stage_columns(self, stage_elem: etree._Element, stage: DSStage):
        """Parse columns for a stage"""
        # Look for column definitions in various formats
        column_patterns = [
            './/Column',
            './/OutputColumn',
            './/InputColumn',
            './/SubRecord[@Type="MetaColumn"]',
        ]
        
        for pattern in column_patterns:
            for col_elem in stage_elem.findall(pattern):
                column = self._parse_column(col_elem)
                if column:
                    stage.columns.append(column)
    
    def _parse_column(self, col_elem: etree._Element) -> Optional[DSColumn]:
        """Parse a single column element"""
        name = col_elem.get('Name') or col_elem.get('Identifier')
        if not name:
            name_elem = col_elem.find('Name')
            if name_elem is not None:
                name = name_elem.text
        
        if not name:
            return None
        
        # Get data type
        ds_type = col_elem.get('SqlType') or col_elem.get('Type') or 'VarChar'
        sql_type = DS_TO_POSTGRES_TYPE_MAP.get(ds_type, 'VARCHAR')
        
        # Get length/precision
        length = None
        scale = None
        
        length_str = col_elem.get('Length') or col_elem.get('Precision')
        if length_str:
            try:
                length = int(length_str)
            except ValueError:
                pass
        
        scale_str = col_elem.get('Scale')
        if scale_str:
            try:
                scale = int(scale_str)
            except ValueError:
                pass
        
        # Get nullable
        nullable_str = col_elem.get('Nullable', 'true')
        nullable = nullable_str.lower() in ('true', '1', 'yes')
        
        # Get derivation/expression
        derivation = col_elem.get('Derivation') or col_elem.get('Expression')
        if not derivation:
            deriv_elem = col_elem.find('Derivation')
            if deriv_elem is not None:
                derivation = deriv_elem.text
        
        return DSColumn(
            name=name,
            sql_type=sql_type,
            length=length,
            scale=scale,
            nullable=nullable,
            derivation=derivation
        )
    
    def _parse_links(self, root: etree._Element):
        """Parse all links from the DSX"""
        # Find link records
        link_patterns = [
            './/Record[@Type="DSLinkType"]',
            './/Link',
            './/DSLink',
        ]
        
        for pattern in link_patterns:
            for link_elem in root.findall(pattern):
                link = self._parse_single_link(link_elem)
                if link:
                    self.links_dict[link.name] = link
                    self.job.links.append(link)
    
    def _parse_single_link(self, link_elem: etree._Element) -> Optional[DSLink]:
        """Parse a single link element"""
        name = link_elem.get('Identifier') or link_elem.get('Name')
        if not name:
            return None
        
        source = link_elem.get('SourceStage') or link_elem.get('FromStage') or ''
        target = link_elem.get('TargetStage') or link_elem.get('ToStage') or ''
        
        # Try to find in properties
        for prop in link_elem.findall('.//Property'):
            prop_name = prop.get('Name', '')
            if prop_name == 'SourceStage':
                source = prop.text or source
            elif prop_name == 'TargetStage':
                target = prop.text or target
        
        link = DSLink(
            name=name,
            source_stage=source,
            target_stage=target
        )
        
        # Parse link columns
        for col_elem in link_elem.findall('.//Column'):
            column = self._parse_column(col_elem)
            if column:
                link.columns.append(column)
        
        return link
    
    def _parse_parameters(self, root: etree._Element):
        """Parse job parameters"""
        for param in root.findall('.//Parameter'):
            name = param.get('Name') or param.get('Identifier')
            value = param.get('Default') or param.text or ''
            if name:
                self.job.parameters[name] = value
    
    def _build_stage_relationships(self):
        """Build input/output link relationships for stages"""
        for link in self.job.links:
            # Add output link to source stage
            if link.source_stage in self.stages_dict:
                self.stages_dict[link.source_stage].output_links.append(link.name)
            
            # Add input link to target stage
            if link.target_stage in self.stages_dict:
                self.stages_dict[link.target_stage].input_links.append(link.name)
    
    def _parse_column_sections(self, root: etree._Element):
        """Parse DSINPUTCOLUMNS and DSOUTPUTCOLUMNS sections"""
        # These are common in text-based DSX formats
        text_content = etree.tostring(root, encoding='unicode')
        
        # Extract column blocks
        input_col_pattern = r'BEGIN DSINPUTCOLUMNS(.*?)END DSINPUTCOLUMNS'
        output_col_pattern = r'BEGIN DSOUTPUTCOLUMNS(.*?)END DSOUTPUTCOLUMNS'
        
        # Process matches if found
        for match in re.finditer(input_col_pattern, text_content, re.DOTALL):
            self._process_column_block(match.group(1), 'input')
        
        for match in re.finditer(output_col_pattern, text_content, re.DOTALL):
            self._process_column_block(match.group(1), 'output')
    
    def _process_column_block(self, block: str, col_type: str):
        """Process a column definition block"""
        # Parse column definitions from block
        lines = block.strip().split('\n')
        for line in lines:
            line = line.strip()
            if not line or line.startswith('//'):
                continue
            # Column parsing logic here
    
    def _parse_text_format(self, content: str) -> DSJob:
        """
        Parse text-based DSX format (older DataStage versions)
        """
        job_name = 'unnamed_job'
        
        # Extract job name
        name_match = re.search(r'Identifier\s*"([^"]+)"', content)
        if name_match:
            job_name = name_match.group(1)
        
        self.job = DSJob(name=job_name, job_type='Parallel')
        
        # Parse stages from BEGIN DSRECORD blocks
        stage_pattern = r'BEGIN DSRECORD(.*?)END DSRECORD'
        for match in re.finditer(stage_pattern, content, re.DOTALL):
            block = match.group(1)
            self._parse_text_stage_block(block)
        
        return self.job
    
    def _parse_text_stage_block(self, block: str):
        """Parse a stage from text-based DSX format"""
        # Extract identifier
        ident_match = re.search(r'Identifier\s*"([^"]+)"', block)
        if not ident_match:
            return
        
        name = ident_match.group(1)
        
        # Determine type
        stage_type = 'Unknown'
        type_match = re.search(r'OLEType\s*"([^"]+)"', block)
        if type_match:
            stage_type_raw = type_match.group(1)
            stage_type = STAGE_TYPE_MAP.get(stage_type_raw, stage_type_raw)
        
        stage = DSStage(name=name, stage_type=stage_type)
        
        # Parse columns
        col_pattern = r'Name\s*"([^"]+)".*?SqlType\s*"([^"]+)"'
        for col_match in re.finditer(col_pattern, block, re.DOTALL):
            col_name = col_match.group(1)
            ds_type = col_match.group(2)
            sql_type = DS_TO_POSTGRES_TYPE_MAP.get(ds_type, 'VARCHAR')
            
            stage.columns.append(DSColumn(
                name=col_name,
                sql_type=sql_type
            ))
        
        # Parse derivations
        deriv_pattern = r'Derivation\s*"([^"]*)"'
        for deriv_match in re.finditer(deriv_pattern, block):
            derivation = deriv_match.group(1)
            if derivation:
                stage.properties['derivation'] = derivation
        
        self.stages_dict[name] = stage
        self.job.stages.append(stage)


def parse_dsx_file(file_content: bytes) -> DSJob:
    """
    Convenience function to parse a DSX file
    
    Args:
        file_content: Raw bytes content of the DSX file
        
    Returns:
        DSJob object representing the parsed job
    """
    parser = DSXParser()
    return parser.parse(file_content)
