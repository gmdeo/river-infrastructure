"""
MinIO bucket initialization script for River Intelligence.

This script creates and initializes the required MinIO buckets for storing
analysis results and artifacts.
"""

import os
import sys
from minio import Minio
from minio.error import S3Error


def get_minio_client():
    """Create and return a MinIO client using environment variables."""
    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    access_key = os.getenv(
        "MINIO_ACCESS_KEY",
        os.getenv("MINIO_ROOT_USER", "minioadmin")
    )
    secret_key = os.getenv(
        "MINIO_SECRET_KEY",
        os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")
    )
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
    
    return Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)


def ensure_bucket_exists(client: Minio, bucket_name: str):
    """Create bucket if it doesn't exist."""
    try:
        if not client.bucket_exists(bucket_name):
            client.make_bucket(bucket_name)
            print(f"✓ Created bucket: {bucket_name}")
        else:
            print(f"✓ Bucket already exists: {bucket_name}")
    except S3Error as e:
        print(f"✗ Error creating bucket {bucket_name}: {e}")
        raise


def init_minio_buckets():
    """Initialize all required MinIO buckets."""
    required_buckets = [
        os.getenv("MINIO_BUCKET_RESULTS", "river-results"),
        "river-uploads",  # Optional: for future file uploads
    ]
    
    try:
        client = get_minio_client()
        endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
        print("Connecting to MinIO...")
        
        # Check connection
        buckets_info = client.list_buckets()
        print(f"✓ Connected to MinIO (endpoint: {endpoint})")
        print(f"  Existing buckets: {[b.name for b in buckets_info]}")
        
        # Create required buckets
        print("\nInitializing buckets...")
        for bucket in required_buckets:
            ensure_bucket_exists(client, bucket)
        
        print("\n✓ MinIO initialization complete")
        return True
        
    except S3Error as e:
        print(f"\n✗ MinIO connection error: {e}")
        return False
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        return False


if __name__ == "__main__":
    success = init_minio_buckets()
    sys.exit(0 if success else 1)