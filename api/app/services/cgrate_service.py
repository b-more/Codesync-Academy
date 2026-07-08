# app/services/cgrate_service.py - CGrate Service Implementation

import logging
import httpx
import xml.etree.ElementTree as ET
from datetime import datetime
import uuid
from decimal import Decimal
from typing import Dict, Optional, Any

logger = logging.getLogger(__name__)

class CGrateService:
    """CGrate service for handling mobile money transactions."""
    
    def __init__(self, config=None):
        """Initialize CGrate service with optional config."""
        if config:
            self.soap_url = config.get('CGRATE_SOAP_URL')
            self.username = config.get('CGRATE_USERNAME')
            self.password = config.get('CGRATE_PASSWORD')
            self.timeout = int(config.get('CGRATE_TIMEOUT', 30))
            self.retry_attempts = int(config.get('CGRATE_RETRY_ATTEMPTS', 3))
            self.mock_mode = config.get('CGRATE_MOCK_MODE', False)
        else:
            # Default configuration
            self.soap_url = 'https://543.cgrate.co.zm/Konik/KonikWs'
            self.username = '1751463093895'
            self.password = 'D6cQ21d0'
            self.timeout = 30
            self.retry_attempts = 3
            self.mock_mode = False
        
        logger.info(f"CGrate service initialized (Mock: {self.mock_mode}, URL: {self.soap_url})")
    
    def get_service_status(self) -> Dict[str, Any]:
        """Get service status."""
        return {
            'available': True,
            'mode': 'mock' if self.mock_mode else 'live',
            'url': self.soap_url
        }
    
    def process_customer_payment(self, amount: float, customer_mobile: str, 
                               payment_reference: str) -> Dict[str, Any]:
        """Process customer payment request - matches actual CGrate API."""
        logger.info(f"Processing payment: Amount={amount}, Mobile={customer_mobile}, Ref={payment_reference}")
        
        if self.mock_mode:
            return self._mock_process_payment(amount, customer_mobile, payment_reference)
        
        try:
            # Build SOAP request exactly as per Postman collection
            soap_request = self._build_payment_request(amount, customer_mobile, payment_reference)
            
            # Send request
            response = self._send_soap_request(soap_request)
            
            # Parse response
            result = self._parse_payment_response(response)
            
            logger.info(f"Payment result: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Payment processing error: {str(e)}", exc_info=True)
            return {
                'success': False,
                'message': str(e),
                'error_code': 'SYSTEM_ERROR'
            }
    
    def query_customer_payment(self, payment_reference: str) -> Dict[str, Any]:
        """Query customer payment status - matches actual CGrate API."""
        logger.info(f"Querying payment status for reference: {payment_reference}")
        
        if self.mock_mode:
            return self._mock_query_status(payment_reference)
        
        try:
            # Build status query request
            soap_request = self._build_status_query(payment_reference)
            
            # Send request
            response = self._send_soap_request(soap_request)
            
            # Parse response
            result = self._parse_status_response(response)
            
            logger.info(f"Status query result: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Status query error: {str(e)}", exc_info=True)
            return {
                'payment_complete': False,
                'payment_status': 'error',
                'message': str(e)
            }
    
    def get_account_balance(self) -> Dict[str, Any]:
        """Get account balance - matches actual CGrate API."""
        logger.info("Checking CGrate account balance")
        
        if self.mock_mode:
            return {
                'success': True,
                'balance': 10000.0,
                'currency': 'ZMW'
            }
        
        try:
            # Build balance request
            soap_request = self._build_balance_request()
            
            # Send request
            response = self._send_soap_request(soap_request)
            
            # Parse response
            result = self._parse_balance_response(response)
            
            logger.info(f"Balance check result: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Balance check error: {str(e)}", exc_info=True)
            return {
                'success': False,
                'message': str(e)
            }
    
    def _build_payment_request(self, amount: float, customer_mobile: str, payment_reference: str) -> str:
        """Build SOAP payment request exactly as per Postman collection."""
        # Format mobile number (remove +260 prefix if present)
        mobile = customer_mobile.replace('+260', '0').replace('+', '')
        if mobile.startswith('260'):
            mobile = '0' + mobile[3:]
        
        # Format amount as integer (CGrate expects whole numbers only)
        formatted_amount = str(int(round(float(amount))))
        
        logger.info(f"Formatted payment request - Amount: {formatted_amount} (from {amount}), Mobile: {mobile}, Ref: {payment_reference}")
        
        # Build SOAP envelope exactly as in Postman collection
        soap_body = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:kon="http://konik.cgrate.com">
    <soapenv:Header>
        <wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd" soapenv:mustUnderstand="1">
            <wsse:UsernameToken xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd" wsu:Id="{self.username}">
                <wsse:Username>{self.username}</wsse:Username>
                <wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">{self.password}</wsse:Password>
            </wsse:UsernameToken>
        </wsse:Security>
    </soapenv:Header>
    <soapenv:Body>
        <kon:processCustomerPayment>
            <transactionAmount>{formatted_amount}</transactionAmount>
            <customerMobile>{mobile}</customerMobile>
            <paymentReference>{payment_reference}</paymentReference>
        </kon:processCustomerPayment>
    </soapenv:Body>
</soapenv:Envelope>"""
        
        return soap_body
    
    def _build_status_query(self, payment_reference: str) -> str:
        """Build SOAP status query request."""
        soap_body = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:kon="http://konik.cgrate.com">
    <soapenv:Header>
        <wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd" soapenv:mustUnderstand="1">
            <wsse:UsernameToken xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd" wsu:Id="{self.username}">
                <wsse:Username>{self.username}</wsse:Username>
                <wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">{self.password}</wsse:Password>
            </wsse:UsernameToken>
        </wsse:Security>
    </soapenv:Header>
    <soapenv:Body>
        <kon:queryCustomerPayment>
            <paymentReference>{payment_reference}</paymentReference>
        </kon:queryCustomerPayment>
    </soapenv:Body>
</soapenv:Envelope>"""
        
        return soap_body
    
    def _build_balance_request(self) -> str:
        """Build SOAP balance request."""
        soap_body = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:kon="http://konik.cgrate.com">
    <soapenv:Header>
        <wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd" soapenv:mustUnderstand="1">
            <wsse:UsernameToken xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd" wsu:Id="{self.username}">
                <wsse:Username>{self.username}</wsse:Username>
                <wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">{self.password}</wsse:Password>
            </wsse:UsernameToken>
        </wsse:Security>
    </soapenv:Header>
    <soapenv:Body>
        <kon:getAccountBalance/>
    </soapenv:Body>
</soapenv:Envelope>"""
        
        return soap_body
    
    def _send_soap_request(self, soap_body: str) -> str:
        """Send SOAP request to CGrate."""
        headers = {
            'Content-Type': 'application/soap+xml',
            'SOAPAction': '""'
        }

        logger.debug(f"Sending SOAP request to {self.soap_url}")
        logger.debug(f"Request body: {soap_body}")

        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                self.soap_url,
                content=soap_body,
                headers=headers
            )

        logger.debug(f"Response status: {response.status_code}")
        logger.debug(f"Response body: {response.text}")

        response.raise_for_status()
        return response.text
    
    def _parse_payment_response(self, response: str) -> Dict[str, Any]:
        """Parse payment response based on actual CGrate API response format."""
        try:
            root = ET.fromstring(response)
            
            response_elem = root.find('.//{http://konik.cgrate.com}processCustomerPaymentResponse')
            
            if response_elem is not None:
                return_elem = response_elem.find('return')
                if return_elem is not None:
                    response_code = return_elem.findtext('responseCode', '')
                    response_message = return_elem.findtext('responseMessage', '')
                    payment_id = return_elem.findtext('paymentID', '')
                    
                    success = response_code == "0"
                    
                    return {
                        'success': success,
                        'message': response_message,
                        'paymentID': payment_id,
                        'responseCode': response_code,
                        'network': 'Unknown'
                    }
            
            return {
                'success': False,
                'message': 'Invalid response format from CGrate',
                'error_code': 'PARSE_ERROR'
            }
            
        except Exception as e:
            logger.error(f"Response parsing error: {str(e)}")
            logger.error(f"Response content: {response}")
            return {
                'success': False,
                'message': f'Response parsing error: {str(e)}',
                'error_code': 'PARSE_ERROR'
            }
    
    def _parse_status_response(self, response: str) -> Dict[str, Any]:
        """Parse status query response."""
        try:
            root = ET.fromstring(response)
            
            response_elem = root.find('.//{http://konik.cgrate.com}queryCustomerPaymentResponse')
            
            if response_elem is not None:
                return_elem = response_elem.find('return')
                if return_elem is not None:
                    response_code = return_elem.findtext('responseCode', '')
                    response_message = return_elem.findtext('responseMessage', '')
                    payment_status = return_elem.findtext('paymentStatus', 'unknown')
                    
                    return {
                        'payment_complete': response_code == "0" and payment_status.lower() in ['completed', 'successful'],
                        'payment_status': payment_status,
                        'message': response_message,
                        'responseCode': response_code
                    }
            
            return {
                'payment_complete': False,
                'payment_status': 'unknown',
                'message': 'Invalid response format'
            }
            
        except Exception as e:
            logger.error(f"Status response parsing error: {str(e)}")
            return {
                'payment_complete': False,
                'payment_status': 'error',
                'message': f'Response parsing error: {str(e)}'
            }
    
    def _parse_balance_response(self, response: str) -> Dict[str, Any]:
        """Parse balance response."""
        try:
            root = ET.fromstring(response)
            
            response_elem = root.find('.//{http://konik.cgrate.com}getAccountBalanceResponse')
            
            if response_elem is not None:
                return_elem = response_elem.find('return')
                if return_elem is not None:
                    response_code = return_elem.findtext('responseCode', '')
                    balance = float(return_elem.findtext('balance', '0'))
                    currency = return_elem.findtext('currency', 'ZMW')
                    
                    return {
                        'success': response_code == "0",
                        'balance': balance,
                        'currency': currency,
                        'responseCode': response_code
                    }
            
            return {
                'success': False,
                'message': 'Invalid response format'
            }
            
        except Exception as e:
            logger.error(f"Balance response parsing error: {str(e)}")
            return {
                'success': False,
                'message': f'Response parsing error: {str(e)}'
            }
    
    # Mock methods for testing
    def _mock_process_payment(self, amount: float, customer_mobile: str,
                            payment_reference: str) -> Dict[str, Any]:
        """Mock payment processing."""
        logger.info(f"MOCK: Processing payment of {amount} from {customer_mobile}")
        
        if 'fail' in payment_reference.lower():
            return {
                'success': False,
                'message': 'Mock payment failed',
                'error_code': 'MOCK_FAIL',
                'responseCode': '999'
            }
        
        if 'duplicate' in payment_reference.lower():
            return {
                'success': False,
                'message': 'Duplicate reference',
                'error_code': '104',
                'responseCode': '104'
            }
        
        return {
            'success': True,
            'message': 'Successful',
            'paymentID': f'MOCK_{uuid.uuid4().hex[:8].upper()}',
            'responseCode': '0',
            'network': 'MockNetwork'
        }
    
    def _mock_query_status(self, payment_reference: str) -> Dict[str, Any]:
        """Mock status query."""
        logger.info(f"MOCK: Querying status for {payment_reference}")
        
        return {
            'payment_complete': True,
            'payment_status': 'completed',
            'message': 'Mock payment completed',
            'responseCode': '0'
        }


# Global service instance management
_cgrate_service = None
_cgrate_config = None

def get_cgrate_service() -> CGrateService:
    """Get or create CGrate service instance."""
    global _cgrate_service, _cgrate_config
    
    if _cgrate_service is None:
        _cgrate_service = CGrateService(_cgrate_config)
    
    return _cgrate_service

def configure_cgrate_service(config: Dict[str, Any]):
    """Configure CGrate service with app config."""
    global _cgrate_config
    _cgrate_config = config

def check_balance():
    """Legacy method for checking balance."""
    service = get_cgrate_service()
    return service.get_account_balance()
