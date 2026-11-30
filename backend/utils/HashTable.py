import math

class HashTable:

    def __init__(self, size=100):
        self.load_factor = 1.6 # so we allow 60% extra space to allow for more efficient access even with collisions in a full table
        self.size = math.ceil(size*self.load_factor)  # Number of buckets
        self.table = [[] for _ in range(self.size)]  # buckets

    def _hash(self, key):
        return hash(key) % self.size

    def insert(self, key, value):
        index = self._hash(key)
        bucket = self.table[index]

        # Check if key already exists in the bucket
        for i, (key_at_bucket, value_at_bucket) in enumerate(bucket):
            if key_at_bucket == key:
                bucket[i] = (key, value)  # Update existing key
                return

        bucket.append((key, value)) # If the key doesn't exist

    def get(self, key):
        index = self._hash(key)
        bucket = self.table[index]

        for k, v in bucket:
            if k == key: return v
        # If the key is not found, raise an error
        print(f"Utils/Hashtable: Key '{key}' is not found in the hash table.")
        return None

    def delete(self, key):
        """Remove a key-value pair from the hash table."""
        index = self._hash(key)
        bucket = self.table[index]

        for i, (key_at_bucket, value_at_bucket) in enumerate(bucket):
            if key_at_bucket == key:
                del bucket[i]  # Remove the key-value pair
                return
        print (f"Utils/HashTable: Key '{key}' not found in hash table")
        return


if __name__ == "__main__":
    # test code for hash table with bus stop data
    hash_table = HashTable(size = 10)
    hash_table.insert(key='210021001800', value={'CommonName': 'Potters Bar, o/s Bus Garage', 'Longitude': -0.175405, 'Latitude': 51.697646})
    hash_table.insert(key='210021001780', value={'CommonName': 'Potters Bar, opp Cask & Stillage', 'Longitude': -0.178189, 'Latitude': 51.693553})
    hash_table.insert(key='210021001820', value={'CommonName': 'Little Heath, nr Quakers Lane', 'Longitude': -0.175402, 'Latitude': 51.700964})
    hash_table.insert(key='210021001900', value={'CommonName': 'Little Heath, o/s Mount Grace School', 'Longitude': -0.183477, 'Latitude': 51.703499})
    hash_table.insert(key='210021001500', value={'CommonName': 'Potters Bar, o/s Tesco', 'Longitude': -0.182165, 'Latitude': 51.692904})
    hash_table.delete('210021001500')
    print('-'*30)
    print(hash_table.get('210021001800'))
    print('-'*30)
    print(hash_table.get('210021001780'))
    print('-'*30)
    print(hash_table.get('210021001500'))
