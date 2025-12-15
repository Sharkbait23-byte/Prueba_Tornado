import yaml
import aiomysql
import os

def load_config(file_path):
    with open(file_path, 'r') as file:
        config=yaml.safe_load(file)
        
        if not isinstance(config.get('connection'), dict):
            raise ValueError("Invalid YAML format: 'connection' should be a dictionary.")

        for key, value in config['connection'].items():
            if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                env_var = value[2:-1]  # Extract variable name (e.g., DB_USER)
                config['connection'][key] = os.getenv(env_var, "default_value")  # Replace with ENV var

        return config

class DatabaseConnection:
    def __init__(self, config):
        self.config=config
        self.pool= None
    
    async def connect(self):
        try:
            self.pool=await aiomysql.create_pool(
                    host=self.config['connection']['host'],
                    user=self.config['connection']['user'],
                    password=self.config['connection']['password'],
                    db=self.config['connection']['database'],
                    minsize=1,
                    maxsize=10,
                    )
            print("Connection Succesful")
        except Exception as e:
            print(f"Error: {e}")

    async def close(self):
        if self.pool:
            self.pool.close()
            await self.pool.wait_closed()
            print("Connection closed successfully")

    async def __aenter__(self):
        """Enable async with support"""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        """Cleanup on exit"""
        await self.close()



    async def fetch_one(self, query, params=None):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cursor:
                await cursor.execute(query, params or ())
                return await cursor.fetchone()

    async def fetch_all(self, query, params=None):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cursor:
                await cursor.execute(query, params or ())
                return await cursor.fetchall()

    async def execute(self, query, params=None):
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(query, params or())
                await conn.commit()

class QueryLoader:
    def __init__(self, config):
        self.queries=config.get('queries', {})

    def get_query(self, query_name):
        return self.queries.get(query_name, {}).get('query', None)

class CookiesLoader:
    def __init__(self, config):
        self.key=config.get('tornado',{}).get('cookie',None)

    def get_cookie(self):
        return self.key




    
