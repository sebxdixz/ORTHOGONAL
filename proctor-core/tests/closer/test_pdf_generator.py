"""Tests for PDF report generator."""

import pytest
from pathlib import Path

from app.services.closer.pdf import PDFGenerator, calculate_integrity_hash, verify_file_hash


class TestPDFGenerator:
    """Tests for PDFGenerator."""
    
    @pytest.fixture
    def generator(self):
        """Create generator instance."""
        return PDFGenerator()
    
    def test_calculate_data_hash_is_deterministic(self, generator, sample_kpis, sample_vendors):
        """Test that data hash is deterministic."""
        hash1 = generator._calculate_data_hash(sample_kpis, sample_vendors)
        hash2 = generator._calculate_data_hash(sample_kpis, sample_vendors)
        
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex length
    
    def test_calculate_data_hash_changes_with_data(self, generator, sample_kpis, sample_vendors):
        """Test that hash changes when data changes."""
        hash1 = generator._calculate_data_hash(sample_kpis, sample_vendors)
        
        # Modify KPIs
        modified_kpis = sample_kpis.copy()
        modified_kpis["total_cases"] = 999
        
        hash2 = generator._calculate_data_hash(modified_kpis, sample_vendors)
        
        assert hash1 != hash2
    
    def test_generate_creates_file(
        self,
        generator,
        sample_kpis,
        sample_vendors,
        temp_output_dir,
    ):
        """Test that generate creates a file (PDF or HTML fallback)."""
        output_path = temp_output_dir / "test_report.pdf"
        
        result_path, data_hash, file_hash = generator.generate(
            kpis=sample_kpis,
            vendors=sample_vendors,
            discrepancy_analysis={
                "amount_mismatch": {"count": 1, "total_amount": 500.0, "avg_amount": 500.0},
            },
            tenant_name="Test Corporation",
            report_period="January 2026",
            output_path=output_path,
        )
        
        assert result_path.exists()
        assert len(data_hash) == 64
        assert len(file_hash) == 64
    
    def test_data_hash_embedded_in_report(
        self,
        generator,
        sample_kpis,
        sample_vendors,
        temp_output_dir,
    ):
        """Test that data hash is returned for embedding."""
        output_path = temp_output_dir / "test_hash.pdf"
        
        _, data_hash, _ = generator.generate(
            kpis=sample_kpis,
            vendors=sample_vendors,
            discrepancy_analysis={},
            tenant_name="Test Corp",
            report_period="January 2026",
            output_path=output_path,
        )
        
        # Verify hash is valid SHA-256
        assert len(data_hash) == 64
        assert all(c in "0123456789abcdef" for c in data_hash)


class TestIntegrityFunctions:
    """Tests for standalone integrity functions."""
    
    def test_calculate_integrity_hash(self, sample_kpis, sample_vendors):
        """Test standalone hash calculation."""
        hash_value = calculate_integrity_hash(sample_kpis, sample_vendors)
        
        assert len(hash_value) == 64
        assert all(c in "0123456789abcdef" for c in hash_value)
    
    def test_verify_file_hash(self, temp_output_dir):
        """Test file hash verification."""
        # Create a test file
        test_file = temp_output_dir / "test.txt"
        test_file.write_text("Hello, World!")
        
        # Calculate expected hash
        import hashlib
        expected_hash = hashlib.sha256(b"Hello, World!").hexdigest()
        
        # Verify
        assert verify_file_hash(test_file, expected_hash) is True
        assert verify_file_hash(test_file, "wrong_hash") is False
