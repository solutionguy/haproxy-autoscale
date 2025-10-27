import boto3
from botocore.exceptions import ClientError, NoCredentialsError
import logging
import subprocess
import urllib.request
from mako.template import Template
from datetime import datetime, timezone

__version__ = '0.6.0'


def get_self_instance_id():
    '''
    Get this instance's id.
    '''
    logging.debug('get_self_instance_id()')
    response = urllib.request.urlopen('http://169.254.169.254/1.0/meta-data/instance-id')
    instance_id = response.read().decode('utf-8')
    return instance_id


def steal_elastic_ip(access_key=None, secret_key=None, ip=None, region=None):
    '''
    Assign an elastic IP to this instance.
    '''
    logging.debug('steal_elastic_ip()')
    instance_id = get_self_instance_id()

    # Create EC2 client with credentials if provided
    if access_key and secret_key:
        ec2 = boto3.client('ec2',
                          aws_access_key_id=access_key,
                          aws_secret_access_key=secret_key,
                          region_name=region)
    else:
        ec2 = boto3.client('ec2', region_name=region)

    ec2.associate_address(InstanceId=instance_id, PublicIp=ip)


def get_running_instances(access_key=None, secret_key=None, security_group=None, region=None, safe_mode=False, delay=0):
    '''
    Get all running instances. Only within a security group if specified.
    '''
    logging.debug('get_running_instances()')

    instances_all_regions_list = []

    # Get list of regions
    if region is None:
        if access_key and secret_key:
            ec2_client = boto3.client('ec2',
                                     aws_access_key_id=access_key,
                                     aws_secret_access_key=secret_key)
        else:
            ec2_client = boto3.client('ec2')

        regions = ec2_client.describe_regions()['Regions']
        region_names = [r['RegionName'] for r in regions]
    else:
        region_names = [region]

    for region_name in region_names:
        # Create EC2 resource for this region
        if access_key and secret_key:
            ec2 = boto3.resource('ec2',
                                region_name=region_name,
                                aws_access_key_id=access_key,
                                aws_secret_access_key=secret_key)
        else:
            ec2 = boto3.resource('ec2', region_name=region_name)

        running_instances = []
        try:
            # Filter instances by security group and running state
            instances = ec2.instances.filter(
                Filters=[
                    {'Name': 'instance.group-name', 'Values': [security_group]},
                    {'Name': 'instance-state-name', 'Values': ['running']}
                ]
            )

            for instance in instances:
                # Check if instance has been running longer than delay
                if delay > 0:
                    launch_time = instance.launch_time
                    # Ensure launch_time is timezone-aware
                    if launch_time.tzinfo is None:
                        launch_time = launch_time.replace(tzinfo=timezone.utc)
                    now = datetime.now(timezone.utc)
                    time_running = (now - launch_time).total_seconds()

                    if time_running > delay:
                        running_instances.append(instance)
                else:
                    running_instances.append(instance)

        except ClientError as e:
            logging.error('Region [%s] inaccessible: %s', region_name, str(e))
            if safe_mode:
                logging.error('Safe mode enabled. No new haproxy cfg is generated. Exit now.')
                exit(1)
        except NoCredentialsError:
            logging.error('No AWS credentials found')
            if safe_mode:
                logging.error('Safe mode enabled. No new haproxy cfg is generated. Exit now.')
                exit(1)

        if running_instances:
            for instance in running_instances:
                instances_all_regions_list.append(instance)

    return instances_all_regions_list


def exists_empty_security_group(instances):
    for sg, instances in instances.items():
        if not instances:
            logging.error('There is no instance in security group %s', sg)
            return True
    return False


def file_contents(filename=None, content=None):
    '''
    Just return the contents of a file as a string or write if content
    is specified. Returns the contents of the filename either way.
    '''
    logging.debug('file_contents()')
    if content:
        with open(filename, 'w') as f:
            f.write(content)

    try:
        with open(filename, 'r') as f:
            text = f.read()
    except FileNotFoundError:
        text = None
    except IOError as e:
        logging.warning('Error reading file %s: %s', filename, str(e))
        text = None

    return text


def generate_haproxy_config(template=None, instances=None):
    '''
    Generate an haproxy configuration based on the template and instances list.
    '''
    return Template(filename=template).render(instances=instances)


def reload_haproxy(args):
    '''
    Reload haproxy, either by an Ubuntu service or standalone binary
    '''
    logging.info('Reloading haproxy.')

    if args.haproxy:
        # Get PID if haproxy is already running.
        logging.debug('Fetching PID from %s.', args.pid)
        pid = file_contents(filename=args.pid)
        command = '''%s -p %s -f %s -sf %s''' % (args.haproxy, args.pid, args.output, pid or '')

    else:
        command = "/sbin/service %s reload" % args.servicename

    logging.debug('Executing: %s', command)
    subprocess.call(command, shell=True)


class Backends(object):
    """
    this class is used for the tests functionality    
    """

    # instances without these tags will be excluded from backends
    required_keys = ['AppName',
                     'AppPort']

    backend_templates = {'default': {'mode': 'http',
                                     'option': 'httpchk',
                                     'balance': 'roundrobin'},
                         'ssl-backend': {'mode': 'https',
                                         'option': 'httpchk',
                                         'balance': 'roundrobin'}}
    comment = ("# Autogenerated with haproxy_autoscale version %s"
               % __version__)

    def get_acls(self, instances_dict, tabindent, domain, prefixes=None):
        """Generate neatly printed cfg-worthy backends for haproxy.

            Args:
                instances_dict: haproxy_autoscale.get_running_instances return.
                tabindent: Int, number of spaces to prepend hanging config lines.
                domain: Str, TLD to serve all backends from.
                prefixes: List, strings to prepend to acls and backends.
            Returns:
                return_comment: Str, version comment information.
        """

        # flatten all security group lookups into single instance list
        self.all_instances = []
        for instance_list in instances_dict.values():
            for instance in instance_list:
                self.all_instances.append(instance)

        self.all_backends = []
        self.included_instances = []
        self.excluded_instances = []

        if type(prefixes) is list:
            for prefix in prefixes:
                self.required_keys.append(prefix)
        else:
            prefixes = []

        for instance in self.all_instances:
            instance.missing_tags = []
            for key in self.required_keys:
                if key not in instance.tags:
                    instance.missing_tags.append(key)
            if len(instance.missing_tags) == 0:
                self.included_instances.append(instance)
                app_name = instance.tags['AppName']
                prefix_str = ''
                if len(prefixes) > 0:
                    for prefix in prefixes:
                        prefix_str = prefix_str + "%s-" % instance.tags[prefix]

                backend_name = "%s%s" % (prefix_str, app_name)
                instance.tags['backend'] = backend_name
                if backend_name not in self.all_backends:
                    self.all_backends.append(backend_name)
            else:
                self.excluded_instances.append(instance)

        # generate acls and redirects
        tabindent_str = (' ' * tabindent)
        return_str = "\n%s%s" % (tabindent_str, self.comment)
        for backend in self.all_backends:
            return_str = return_str + ("\n%sacl %s hdr(host) -i %s.%s"
                                       % (tabindent_str,
                                          backend,
                                          backend,
                                          domain))
            return_str = return_str + ("\n%suse_backend %s if %s"
                                       % (tabindent_str,
                                          backend,
                                          backend))
        return return_str

    def generate(self, template_name, tabindent, cookie=True):
        """Iterate over all backend objects and generate default backend.
        
        Args:
            template_name: Str, a haproxy_autoscale.Backends.backend_templates.
            tabindent: Int, number of spaces to prepend hanging config lines.
            cookie: Bool, False to disabled sticky sessions.
        Returns:
            return_str: Str, formatted haproxy backend text block.
        """

        template = self.backend_templates.get(template_name)
        tabindent_str = (' ' * tabindent)
        return_str = ''

        # generate backend cfg from template
        for backend in self.all_backends:
            return_str = return_str + ("\n\n%s\nbackend %s"
                                       % (self.comment, backend))
            for key, value in template.items():
                return_str = return_str + "\n%s%s %s" % (tabindent_str,
                                                         key, value)
            if cookie is True:
                return_str = return_str + ("\n%scookie SERVERID insert"
                                           " indirect nocache" % tabindent_str)
            return_str = return_str + "\n"

            # populate backend with instances
            for instance in self.included_instances:
                if instance.tags['backend'] == backend:
                    return_str = return_str + ("\n%sserver %s %s:%s"
                                               % (tabindent_str,
                                                  instance.id,
                                                  instance.private_dns_name,
                                                  instance.tags['AppPort']))
                    if cookie is True:
                        return_str = return_str + " cookie %s" % (instance.id)

        return return_str
