# services/saas/gemini_generator.py
"""
Gemini API integration for generating SaaS HTML/JS/CSS templates.
"""
from __future__ import annotations

import os
import json
from typing import Any, Dict, List, Optional

import httpx

# Gemini API configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")
GEMINI_API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"


def _build_function_spec(func_info: Dict[str, Any]) -> Dict[str, Any]:
    """Build a function specification for the template."""
    return {
        "id": func_info.get("alias") or func_info.get("id"),
        "name": func_info.get("name"),
        "description": func_info.get("description", ""),
        "inputs": func_info.get("inputs", {}),
        "outputs": func_info.get("outputs", {}),
    }


def _build_system_prompt(
    saas_name: str,
    description: str,
    branding: Dict[str, Any],
    functions: List[Dict[str, Any]],
    plans: List[Dict[str, Any]],
) -> str:
    """Build the system prompt for Gemini."""

    func_specs = [_build_function_spec(f) for f in functions]

    # Build branding description with asset URLs
    branding_info = {
        "primary_color": branding.get("primary_color", "#6366f1"),
        "secondary_color": branding.get("secondary_color", "#ec4899"),
    }

    # Include logo URL if provided
    logo_url = branding.get("logo_url")
    if logo_url:
        branding_info["logo_url"] = logo_url

    # Include hero image URL if provided
    hero_image_url = branding.get("hero_image_url")
    if hero_image_url:
        branding_info["hero_image_url"] = hero_image_url

    return f"""You are an expert web developer. Generate a complete, standalone HTML file for a SaaS application.

## SaaS DETAILS
- Name: {saas_name}
- Description: {description}

## BRANDING
{json.dumps(branding_info, indent=2)}

NOTE: If logo_url or hero_image_url are provided, USE THEM in the generated template.
- Use the logo in the header/navbar
- Use the hero image as background or featured image in the hero section

## AVAILABLE FUNCTIONS
The following functions are available via the SaaS API. Each function can be called using the provided helper.
{json.dumps(func_specs, indent=2)}

## PRICING PLANS
{json.dumps(plans, indent=2)}

## REQUIREMENTS
1. Generate a SINGLE HTML file with embedded CSS and JavaScript
2. The design should be modern, responsive, and professional
3. Do NOT brand it as "Functory" - use the provided SaaS name and branding
4. Include these sections:
   - Hero section with the SaaS name and description
   - Features/functions section showing what the SaaS can do
   - Pricing section (if multiple plans)
   - A form/interface to use the main function(s)
   - Footer

## CRITICAL: KEEP THESE PLACEHOLDERS
You MUST include these exact placeholders in your generated HTML. They will be replaced at runtime:

```html
<!-- In the <head> section -->
{{{{FUNCTORY_LOGIN_HELPER}}}}

<!-- Before closing </body> -->
{{{{SAAS_CALL_HELPER}}}}
{{{{SAAS_PLAN_INFO}}}}
```

## JAVASCRIPT HELPERS AVAILABLE
After the placeholders are replaced, these helpers will be available:

1. `window.functoryLogin(callbackUrl)` - Redirects to login, returns to callbackUrl after
2. `window.saasCall(functionId, inputs)` - Calls a SaaS function, returns Promise with result
3. `window.saasUser` - Object with: {{ isLoggedIn, userId, planName, limits }}
4. `window.saasConfig` - Object with: {{ saasId, saasName, functions, currentPlan }}

## EXAMPLE USAGE IN YOUR GENERATED CODE
```javascript
// Check if user is logged in
if (!window.saasUser?.isLoggedIn) {{
    window.functoryLogin(window.location.href);
    return;
}}

// Call a function
const result = await window.saasCall('function-alias', {{ input1: 'value' }});
console.log(result);
```

## OUTPUT FORMAT
Return ONLY the HTML code, no markdown code blocks, no explanations.
Start directly with <!DOCTYPE html> and end with </html>.
"""


def _build_user_prompt(gemini_prompt: str) -> str:
    """Build the user prompt including custom instructions."""
    return f"""Generate the SaaS template now.

ADDITIONAL INSTRUCTIONS FROM CREATOR:
{gemini_prompt}

Remember:
- Return ONLY the HTML code
- Include all required placeholders
- Make it beautiful and functional
- Start with <!DOCTYPE html>"""


async def generate_saas_template(
    saas_name: str,
    description: str,
    branding: Dict[str, Any],
    functions: List[Dict[str, Any]],
    plans: List[Dict[str, Any]],
    gemini_prompt: str,
) -> str:
    """
    Generate a SaaS HTML template using the Gemini API.

    Args:
        saas_name: Name of the SaaS
        description: Description of the SaaS
        branding: Branding configuration (colors, logo, etc.)
        functions: List of function specifications
        plans: List of pricing plans
        gemini_prompt: Custom prompt from the creator

    Returns:
        Generated HTML template string

    Raises:
        ValueError: If Gemini API key is not configured
        httpx.HTTPError: If API call fails
    """
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY environment variable not set")

    system_prompt = _build_system_prompt(
        saas_name=saas_name,
        description=description,
        branding=branding,
        functions=functions,
        plans=plans,
    )

    user_prompt = _build_user_prompt(gemini_prompt)

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": system_prompt + "\n\n" + user_prompt}
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.7,
            "topK": 40,
            "topP": 0.95,
            "maxOutputTokens": 32000,
        },
        "safetySettings": [
            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
        ]
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{GEMINI_API_URL}?key={GEMINI_API_KEY}",
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()

        data = response.json()

        # Extract the generated text
        candidates = data.get("candidates", [])
        if not candidates:
            raise ValueError("No response from Gemini API")

        content = candidates[0].get("content", {})
        parts = content.get("parts", [])
        if not parts:
            raise ValueError("Empty response from Gemini API")

        generated_html = parts[0].get("text", "")

        # Clean up the response (remove markdown code blocks if present)
        generated_html = generated_html.strip()
        if generated_html.startswith("```html"):
            generated_html = generated_html[7:]
        if generated_html.startswith("```"):
            generated_html = generated_html[3:]
        if generated_html.endswith("```"):
            generated_html = generated_html[:-3]
        generated_html = generated_html.strip()

        return generated_html


def inject_runtime_helpers(
    template_html: str,
    saas_id: str,
    saas_name: str,
    functions: List[Dict[str, Any]],
    api_base_url: str,
    login_url: str,
) -> str:
    """
    Inject runtime JavaScript helpers into the template.

    Args:
        template_html: The generated HTML template
        saas_id: SaaS product ID
        saas_name: SaaS product name
        functions: List of available functions
        api_base_url: Base URL for API calls
        login_url: URL for login redirect

    Returns:
        HTML with injected helpers
    """

    # Login helper script
    login_helper = f"""
<script>
// Functory Login Helper
window.functoryLogin = function(callbackUrl) {{
    const encodedCallback = encodeURIComponent(callbackUrl || window.location.href);
    window.location.href = '{login_url}?redirect=' + encodedCallback;
}};
</script>
"""

    # SaaS call helper script
    call_helper = f"""
<script>
// SaaS Call Helper
window.saasConfig = {{
    saasId: '{saas_id}',
    saasName: '{saas_name}',
    apiBase: '{api_base_url}',
    functions: {json.dumps([f.get('alias') or f.get('id') for f in functions])}
}};

window.saasCall = async function(functionId, inputs) {{
    const url = window.saasConfig.apiBase + '/api/saas/' + window.saasConfig.saasId + '/call/' + functionId;

    const response = await fetch(url, {{
        method: 'POST',
        headers: {{
            'Content-Type': 'application/json',
        }},
        credentials: 'include',
        body: JSON.stringify({{ inputs: inputs || {{}} }})
    }});

    if (response.status === 401) {{
        // Not logged in, redirect to login
        window.functoryLogin(window.location.href);
        throw new Error('Authentication required');
    }}

    if (response.status === 403) {{
        const data = await response.json();
        throw new Error(data.detail || 'Access denied or quota exceeded');
    }}

    if (!response.ok) {{
        const data = await response.json();
        throw new Error(data.detail || 'API call failed');
    }}

    return await response.json();
}};
</script>
"""

    # Plan info placeholder (will be filled dynamically per-request)
    plan_info = """
<script>
// SaaS User Info (populated at runtime)
window.saasUser = window.saasUser || {
    isLoggedIn: false,
    userId: null,
    planName: null,
    limits: {}
};
</script>
"""

    # Replace placeholders
    result = template_html
    result = result.replace("{{FUNCTORY_LOGIN_HELPER}}", login_helper)
    result = result.replace("{{SAAS_CALL_HELPER}}", call_helper)
    result = result.replace("{{SAAS_PLAN_INFO}}", plan_info)

    return result


def inject_user_context(
    html: str,
    is_logged_in: bool,
    user_id: Optional[str],
    plan_name: Optional[str],
    limits: Dict[str, int],
    usage: Dict[str, int],
) -> str:
    """
    Inject user-specific context into the HTML.

    Args:
        html: HTML with helpers injected
        is_logged_in: Whether user is logged in
        user_id: User ID if logged in
        plan_name: Current plan name
        limits: Function call limits
        usage: Current usage stats

    Returns:
        HTML with user context
    """
    user_script = f"""
<script>
window.saasUser = {{
    isLoggedIn: {str(is_logged_in).lower()},
    userId: {json.dumps(user_id)},
    planName: {json.dumps(plan_name)},
    limits: {json.dumps(limits)},
    usage: {json.dumps(usage)}
}};
</script>
"""

    # Replace the placeholder plan info with actual user data
    # Find and replace the saasUser initialization
    import re
    pattern = r'<script>\s*//\s*SaaS User Info.*?</script>'
    html = re.sub(pattern, user_script, html, flags=re.DOTALL)

    return html
