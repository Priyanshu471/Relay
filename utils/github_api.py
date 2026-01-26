"""GitHub API utilities for fetching user repositories."""
import httpx
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


async def fetch_user_repos(pat: str, limit: int = 5) -> Optional[List[Dict]]:
    """
    Fetch user's GitHub repositories sorted by recent updates.
    
    Args:
        pat: GitHub Personal Access Token
        limit: Maximum number of repos to fetch (default: 5)
        
    Returns:
        List of repo dicts with name, full_name, and url, or None if error
    """
    url = "https://api.github.com/user/repos"
    
    headers = {
        "Authorization": f"token {pat}",
        "Accept": "application/vnd.github.v3+json"
    }
    
    params = {
        "sort": "updated",
        "direction": "desc",
        "per_page": limit
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, params=params)
            
            if response.status_code == 401:
                logger.error("GitHub authentication failed - invalid PAT")
                return None
            
            if response.status_code != 200:
                logger.error(f"GitHub API error: {response.status_code} - {response.text}")
                return None
            
            repos_data = response.json()
            
            # Extract relevant fields
            repos = []
            for repo in repos_data:
                repos.append({
                    "name": repo.get("name", "Unknown"),
                    "full_name": repo.get("full_name", "Unknown"),
                    "url": repo.get("html_url", ""),
                    "clone_url": repo.get("clone_url", ""),
                    "description": repo.get("description", "No description")
                })
            
            return repos
            
    except httpx.RequestError as e:
        logger.error(f"Network error fetching repos: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error fetching repos: {e}")
        return None


def fetch_user_repos_sync(pat: str, limit: int = 5) -> Optional[List[Dict]]:
    """
    Synchronous version of fetch_user_repos for non-async contexts.
    
    Args:
        pat: GitHub Personal Access Token
        limit: Maximum number of repos to fetch (default: 5)
        
    Returns:
        List of repo dicts with name, full_name, and url, or None if error
    """
    url = "https://api.github.com/user/repos"
    
    headers = {
        "Authorization": f"token {pat}",
        "Accept": "application/vnd.github.v3+json"
    }
    
    params = {
        "sort": "updated",
        "direction": "desc",
        "per_page": limit
    }
    
    try:
        response = httpx.get(url, headers=headers, params=params)
        
        if response.status_code == 401:
            logger.error("GitHub authentication failed - invalid PAT")
            return None
        
        if response.status_code != 200:
            logger.error(f"GitHub API error: {response.status_code} - {response.text}")
            return None
        
        repos_data = response.json()
        
        # Extract relevant fields
        repos = []
        for repo in repos_data:
            repos.append({
                "name": repo.get("name", "Unknown"),
                "full_name": repo.get("full_name", "Unknown"),
                "url": repo.get("html_url", ""),
                "clone_url": repo.get("clone_url", ""),
                "description": repo.get("description", "No description")
            })
        
        return repos
        
    except httpx.RequestError as e:
        logger.error(f"Network error fetching repos: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error fetching repos: {e}")
        return None
