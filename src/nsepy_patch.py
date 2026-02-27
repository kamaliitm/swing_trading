"""
Monkey patch for nsepy to fix Python 3.13 compatibility issue.

The issue: nsepy tries to delete from FrameLocalsProxy which is not allowed in Python 3.13.
This patch fixes the get_history function to work with Python 3.13.
"""

import inspect
from nsepy import history


def patched_get_history(*args, **kwargs):
    """
    Patched version of get_history that works with Python 3.13.
    """
    # Get the original function
    original_get_history = history.get_history
    
    # Create a copy of kwargs to avoid FrameLocalsProxy issues
    frame = inspect.currentframe()
    args_list, _, _, values = inspect.getargvalues(frame)
    
    # Convert FrameLocalsProxy to regular dict
    kwargs_copy = dict(values)
    
    # Remove 'frame' from kwargs if present
    if 'frame' in kwargs_copy:
        del kwargs_copy['frame']
    
    # Call the original function with the cleaned kwargs
    # We need to reconstruct the call properly
    # The original function expects: symbol, start, end, and other optional params
    
    # Extract required parameters
    symbol = kwargs_copy.get('symbol') or (args[0] if args else None)
    start = kwargs_copy.get('start') or (args[1] if len(args) > 1 else None)
    end = kwargs_copy.get('end') or (args[2] if len(args) > 2 else None)
    
    # Get optional parameters
    index = kwargs_copy.get('index', False)
    futures = kwargs_copy.get('futures', False)
    expiry_date = kwargs_copy.get('expiry_date', None)
    strike_price = kwargs_copy.get('strike_price', None)
    option_type = kwargs_copy.get('option_type', None)
    
    # Call original function with proper arguments
    return original_get_history(
        symbol=symbol,
        start=start,
        end=end,
        index=index,
        futures=futures,
        expiry_date=expiry_date,
        strike_price=strike_price,
        option_type=option_type
    )


# Apply the patch
def apply_nsepy_patch():
    """Apply the monkey patch to nsepy's get_history function."""
    import nsepy.history as nsepy_history
    
    # Patch the get_history function
    nsepy_history.get_history = patched_get_history
    
    # Also patch the module-level function
    import nsepy
    if hasattr(nsepy, 'get_history'):
        nsepy.get_history = patched_get_history
