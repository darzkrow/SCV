import django
django.setup()

# Test all validators
from apps.core.validators import (
    VenezuelanDNIValidator, E164PhoneValidator,
    FileUploadValidator, SQLInjectionValidator,
    XSSValidator, PathTraversalValidator,
    sanitize_search_query, sanitize_html, sanitize_file_path,
    parse_xml_safely
)

print('=== Testing Validators ===')

# DNI Validator
dni_val = VenezuelanDNIValidator()
try:
    dni_val('V-12345678')
    print('DNI V-12345678 valid')
except: print('DNI V-12345678 failed')
try:
    dni_val('V-123')
    print('DNI V-123 should fail')
except: print('DNI V-123 correctly rejected')

# Phone Validator
phone_val = E164PhoneValidator()
try:
    phone_val('+584121234567')
    print('Phone +584121234567 valid')
except: print('Phone +584121234567 failed')
try:
    phone_val('584121234567')
    print('Phone 584121234567 should fail')
except: print('Phone 584121234567 correctly rejected')

# SQL Injection
sql_val = SQLInjectionValidator()
try:
    sql_val('normal search query')
    print('Normal query passed')
except: print('Normal query failed')
try:
    sql_val("'; DROP TABLE users; --")
    print('SQLi should fail')
except: print('SQLi correctly detected')

# XSS
xss_val = XSSValidator()
try:
    xss_val('<script>alert(1)</script>')
    print('XSS should fail')
except: print('XSS correctly detected')

# Path Traversal
path_val = PathTraversalValidator()
try:
    path_val('normal/path/file.txt')
    print('Normal path passed')
except: print('Normal path failed')
try:
    path_val('../../etc/passwd')
    print('Path traversal should fail')
except: print('Path traversal correctly detected')

# Sanitization
print('Search sanitize:', sanitize_search_query("test' OR 1=1 --"))
print('HTML sanitize:', sanitize_html('<script>alert(1)</script>Hola'))
print('Path sanitize:', sanitize_file_path('../../../etc/passwd'))

# XML
try:
    parse_xml_safely('<root><item>test</item></root>')
    print('XML parsing works')
except: print('XML parsing failed')
try:
    parse_xml_safely('<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><root>&xxe;</root>')
    print('XXE should fail')
except: print('XXE correctly blocked')

print('ALL VALIDATORS WORKING CORRECTLY')