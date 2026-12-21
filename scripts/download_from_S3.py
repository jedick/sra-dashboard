# download_from_S3.py
# Download SRA metadata files from Amazon S3
# 20261215 jmd v1

import boto3
import os

s3_client = boto3.client("s3")

# Bing search: boto list_objects_v2
# Always end the Prefix with / to target a directory
bucket_name = "sra-pub-metadata-us-east-1"
prefix = "sra/metadata/"

# Use paginators for efficiency and simplicity
paginator = s3_client.get_paginator("list_objects_v2")
page_iterator = paginator.paginate(Bucket=bucket_name, Prefix=prefix)

# For multiple files, list objects with list_objects_v2() and loop through results, calling download_file for each.
for page in page_iterator:
    for obj in page.get("Contents", []):
        # Full file path in bucket
        file_path = obj["Key"]
        # Local file name
        file_name = os.path.basename(file_path)

        if os.path.exists(file_name):
            print(f"Skipping existing file: {file_name}")
        else:
            # Bing search: python download files from S3
            # If you want to write directly to a file-like object (e.g., an open file in binary mode), use download_fileobj
            # This is useful for streaming downloads without storing the entire file in memory
            print(file_path)
            with open(file_name, "wb") as f:
               s3_client.download_fileobj(Bucket=bucket_name, Key=file_path, Fileobj=f)
