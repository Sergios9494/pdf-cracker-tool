#!/usr/bin/env python3
"""
PDF Password Cracker Tool
Improved version with better performance and error handling
Author: Sergios9494
"""

import pikepdf
from tqdm import tqdm
import itertools
import string
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
import time

class PDFCracker:
    def __init__(self, pdf_file, max_workers=4):
        self.pdf_file = pdf_file
        self.max_workers = max_workers
        self.found_password = None
        self.stop_cracking = False
        
    def check_file_exists(self):
        """Check if PDF file exists"""
        if not os.path.exists(self.pdf_file):
            print(f"[-] Error: File '{self.pdf_file}' not found.")
            return False
        return True
    
    def try_password(self, password):
        """Try to decrypt PDF with given password"""
        if self.stop_cracking:
            return None
            
        try:
            with pikepdf.open(self.pdf_file, password=password) as pdf:
                print(f"\n[+] Password found: {password}")
                self.found_password = password
                self.stop_cracking = True
                return password
        except pikepdf._core.PasswordError:
            return None
        except Exception as e:
            print(f"[-] Error with password '{password}': {e}")
            return None

    def generate_passwords(self, charset, min_length, max_length):
        """Generate passwords efficiently"""
        for length in range(min_length, max_length + 1):
            if self.stop_cracking:
                break
            for password in itertools.product(charset, repeat=length):
                if self.stop_cracking:
                    break
                yield ''.join(password)

    def load_wordlist(self, wordlist_file):
        """Load passwords from wordlist file"""
        if not os.path.exists(wordlist_file):
            print(f"[-] Error: Wordlist file '{wordlist_file}' not found.")
            return
            
        try:
            with open(wordlist_file, 'r', encoding='utf-8', errors='ignore') as file:
                for line in file:
                    if self.stop_cracking:
                        break
                    password = line.strip()
                    if password:  # Skip empty lines
                        yield password
        except Exception as e:
            print(f"[-] Error reading wordlist: {e}")

    def estimate_total_passwords(self, charset, min_length, max_length):
        """Estimate total passwords for progress bar"""
        total = 0
        for length in range(min_length, max_length + 1):
            total += len(charset) ** length
        return total

    def crack_with_wordlist(self, wordlist_file):
        """Crack PDF using wordlist"""
        print(f"[+] Starting dictionary attack on {self.pdf_file}")
        print(f"[+] Using wordlist: {wordlist_file}")
        
        passwords = list(self.load_wordlist(wordlist_file))
        total_passwords = len(passwords)
        
        if total_passwords == 0:
            print("[-] No passwords found in wordlist.")
            return None
            
        print(f"[+] Loaded {total_passwords} passwords")
        
        with tqdm(total=total_passwords, desc="Cracking PDF", unit="passwords") as pbar:
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_password = {
                    executor.submit(self.try_password, pwd): pwd 
                    for pwd in passwords
                }
                
                for future in as_completed(future_to_password):
                    if self.stop_cracking:
                        break
                    password = future_to_password[future]
                    try:
                        result = future.result()
                        if result:
                            return result
                    except Exception as e:
                        print(f"[-] Error with password '{password}': {e}")
                    finally:
                        pbar.update(1)
        
        return None

    def crack_with_brute_force(self, charset, min_length, max_length):
        """Crack PDF using brute force"""
        print(f"[+] Starting brute force attack on {self.pdf_file}")
        print(f"[+] Character set: {charset}")
        print(f"[+] Length range: {min_length}-{max_length}")
        
        total_passwords = self.estimate_total_passwords(charset, min_length, max_length)
        print(f"[+] Estimated total passwords: {total_passwords:,}")
        
        if total_passwords > 1000000:  # Warn for large searches
            print("[!] Warning: This may take a very long time!")
            response = input("Continue? (y/N): ")
            if response.lower() != 'y':
                print("[-] Attack cancelled.")
                return None
        
        passwords_generated = 0
        with tqdm(total=total_passwords, desc="Cracking PDF", unit="passwords") as pbar:
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = []
                
                for password in self.generate_passwords(charset, min_length, max_length):
                    if self.stop_cracking:
                        break
                        
                    future = executor.submit(self.try_password, password)
                    futures.append(future)
                    passwords_generated += 1
                    
                    # Process completed futures
                    if len(futures) >= self.max_workers * 2:
                        for future in as_completed(futures[:self.max_workers]):
                            try:
                                result = future.result()
                                if result:
                                    return result
                            except Exception as e:
                                pass
                            finally:
                                pbar.update(1)
                        futures = futures[self.max_workers:]
                
                # Process remaining futures
                for future in as_completed(futures):
                    try:
                        result = future.result()
                        if result:
                            return result
                    except Exception as e:
                        pass
                    finally:
                        pbar.update(1)
        
        return None

def main():
    parser = argparse.ArgumentParser(
        description='PDF Password Cracker - Improved version',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 cracker.py document.pdf --wordlist passwords.txt
  python3 cracker.py document.pdf --generate --min_length 1 --max_length 4
  python3 cracker.py document.pdf --generate --charset "0123456789" --max_length 6
        """
    )
    
    parser.add_argument('pdf_file', help='Path to the password-protected PDF file')
    parser.add_argument('--wordlist', help='Path to the password list file')
    parser.add_argument('--generate', action='store_true', 
                       help='Generate passwords using brute force')
    parser.add_argument('--min_length', type=int, default=1,
                       help='Minimum length of passwords to generate (default: 1)')
    parser.add_argument('--max_length', type=int, default=4,
                       help='Maximum length of passwords to generate (default: 4)')
    parser.add_argument('--charset', type=str, 
                       default=string.ascii_lowercase + string.digits,
                       help='Characters to use for password generation')
    parser.add_argument('--max_workers', type=int, default=4,
                       help='Maximum number of parallel threads (default: 4)')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Enable verbose output')
    
    args = parser.parse_args()
    
    # Create cracker instance
    cracker = PDFCracker(args.pdf_file, args.max_workers)
    
    # Check if file exists
    if not cracker.check_file_exists():
        sys.exit(1)
    
    print(f"[+] Target PDF: {args.pdf_file}")
    print(f"[+] Threads: {args.max_workers}")
    
    start_time = time.time()
    result = None
    
    try:
        if args.wordlist:
            result = cracker.crack_with_wordlist(args.wordlist)
        elif args.generate:
            result = cracker.crack_with_brute_force(
                args.charset, args.min_length, args.max_length
            )
        else:
            print("[-] Error: Either --wordlist or --generate must be specified.")
            print("[-] Use --help for more information.")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n[-] Attack interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"[-] Unexpected error: {e}")
        sys.exit(1)
    
    end_time = time.time()
    duration = end_time - start_time
    
    if result:
        print(f"\n[+] SUCCESS! PDF decrypted with password: {result}")
        print(f"[+] Time taken: {duration:.2f} seconds")
    else:
        print(f"\n[-] FAILED! Unable to decrypt PDF.")
        print(f"[+] Time taken: {duration:.2f} seconds")
        print("[-] Try:")
        print("    - Different wordlist")
        print("    - Larger character set")
        print("    - Longer password length range")

if __name__ == "__main__":
    main()
