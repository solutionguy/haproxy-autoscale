# Upgrade Guide: v0.5.1 to v0.6.0

## Overview
Version 0.6.0 is a major upgrade that migrates the codebase from Python 2 to Python 3 and from boto to boto3. This upgrade brings the project up to modern standards and ensures compatibility with current Python versions.

## Breaking Changes

### Python Version
- **Minimum Python version is now 3.8+**
- Python 2 is no longer supported
- All scripts now use `#!/usr/bin/env python3` shebang

### AWS SDK Migration
- **Migrated from boto to boto3** (AWS SDK for Python v3)
- The boto library is deprecated and no longer maintained
- boto3 provides better performance, features, and continued support

### Code Changes

#### Library Imports
```python
# Old (v0.5.1)
from boto.ec2 import EC2Connection, get_region
import boto.exception
import urllib2

# New (v0.6.0)
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
import urllib.request
```

#### API Changes
The internal API has been updated to use boto3's resource and client interfaces:
- `EC2Connection` is now replaced with `boto3.client('ec2')` or `boto3.resource('ec2')`
- Instance queries now use boto3's filter syntax
- Error handling uses `ClientError` and `NoCredentialsError` from botocore

#### Python 3 Compatibility
- `urllib2` replaced with `urllib.request`
- `.iteritems()` replaced with `.items()`
- `is` operator for integer comparison replaced with `==`
- All file operations now use context managers (`with` statement)
- Better exception handling (no more bare `except:` clauses)
- String responses from urllib decoded to UTF-8

### New Features in v0.6.0

1. **Better Error Handling**
   - Specific exception types instead of bare except clauses
   - More informative error messages
   - Proper logging of AWS errors

2. **Timezone-Aware DateTime**
   - Launch time comparisons now properly handle timezones
   - Uses `datetime.timezone.utc` for consistency

3. **Region Support in Failover**
   - `failover-haproxy.py` now supports `--region` parameter
   - Better handling of multi-region deployments

4. **Improved File Operations**
   - Context managers for all file operations
   - Better error handling for file not found scenarios

## Migration Guide

### 1. Update Python
Ensure you have Python 3.8 or higher installed:
```bash
python3 --version
```

### 2. Update Dependencies
The new dependencies are automatically handled by setup.py:
```bash
sudo pip3 install boto3>=1.28.0 mako>=1.2.0
```

Or install from the repository:
```bash
sudo python3 setup.py install
```

Or via pip:
```bash
sudo pip3 install git+https://github.com/markcaudill/haproxy-autoscale@v0.6.0
```

### 3. Update Your Scripts
If you're calling the scripts directly, update the Python interpreter:
```bash
# Old
/usr/bin/python update-haproxy.py ...

# New
/usr/bin/python3 update-haproxy.py ...
```

### 4. Update Cron Jobs
Update any cron jobs to use Python 3:
```cron
# Old
* * * * * /usr/bin/python /path/to/update-haproxy.py --security-group=...

# New
* * * * * /usr/bin/python3 /path/to/update-haproxy.py --security-group=...
```

### 5. IAM Permissions
The required IAM permissions remain the same:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ec2:AssociateAddress",
        "ec2:DescribeAddresses",
        "ec2:DescribeAvailabilityZones",
        "ec2:DescribeInstanceAttribute",
        "ec2:DescribeInstanceStatus",
        "ec2:DescribeInstances",
        "ec2:DescribeRegions",
        "ec2:DescribeSecurityGroups"
      ],
      "Resource": "*"
    }
  ]
}
```

## Testing

After upgrading, test your configuration:

1. Run in dry-run mode to verify AWS connectivity:
```bash
python3 update-haproxy.py --security-group='your-sg' --output='/tmp/test-haproxy.cfg'
```

2. Check the generated configuration:
```bash
haproxy -c -f /tmp/test-haproxy.cfg
```

3. Enable safe mode for initial production runs:
```bash
python3 update-haproxy.py --security-group='your-sg' --safe-mode
```

## Rollback

If you need to rollback to v0.5.1:
```bash
git checkout v0.5.1
sudo python setup.py install
```

Note: You'll need Python 2.7 and boto for v0.5.1.

## Support

For issues related to this upgrade:
- Check the GitHub issues page
- Ensure you're using Python 3.8+
- Verify boto3 is properly installed
- Check AWS credentials and IAM permissions

## Compatibility Matrix

| Version | Python | AWS SDK | Status |
|---------|--------|---------|--------|
| 0.5.1   | 2.7    | boto    | Legacy |
| 0.6.0   | 3.8+   | boto3   | Current |
