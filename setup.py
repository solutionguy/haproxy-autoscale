#!/usr/bin/env python3

from setuptools import setup

setup(name='haproxy-autoscale',
      version='0.6.0',
      description='HAProxy wrapper for handling auto-scaling EC2 instances.',
      author='Mark Caudill',
      author_email='mark@markcaudill.me',
      url='https://github.com/markcaudill/haproxy-update',
      install_requires=['boto3>=1.28.0', 'mako>=1.2.0'],
      packages=['haproxy_autoscale'],
      scripts=[ 'update-haproxy.py','failover-haproxy.py'],
      license='MIT',
      python_requires='>=3.8'
      )
