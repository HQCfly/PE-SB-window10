import urllib.request
import urllib.error
import argparse
import sys
import os
import ssl

def fetch_uniprot_fasta(uniprot_id, start=None, end=None, output_dir="."):
    """
    Fetches the FASTA sequence for a given UniProt ID.
    Optionally extracts a specific residue range [start, end].
    """
    # Create an unverified SSL context to handle MacOS certificate issues
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE

    url = f"https://rest.uniprot.org/uniprotkb/{uniprot_id}.fasta"
    print(f"Fetching data from: {url}")
    
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, context=ssl_context) as response:
            fasta_data = response.read().decode('utf-8')
            
            # The first line is the header, the rest is the sequence
            lines = fasta_data.strip().split('\n')
            header = lines[0]
            sequence = ''.join(lines[1:])
            
            # Extract subsequence if start and end are provided
            if start is not None and end is not None:
                if start < 1 or end > len(sequence) or start > end:
                    print(f"Error: Invalid range [{start}-{end}]. Sequence length is {len(sequence)}.", file=sys.stderr)
                    return
                
                # Convert 1-based indices to 0-based Python slicing
                sub_sequence = sequence[start-1:end]
                
                # Update header to reflect the range
                new_header = f"{header} | Fragment {start}-{end}"
                
                output_filename = f"{uniprot_id}_{start}_{end}.fasta"
                final_sequence = sub_sequence
                final_header = new_header
                print(f"Extracted residues {start} to {end} (Length: {len(sub_sequence)})")
            else:
                output_filename = f"{uniprot_id}.fasta"
                final_sequence = sequence
                final_header = header
                print(f"Fetched full sequence (Length: {len(sequence)})")
                
            # Format sequence to have 60 characters per line (standard FASTA format)
            formatted_seq = '\n'.join([final_sequence[i:i+60] for i in range(0, len(final_sequence), 60)])
            
            # Write to file
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(output_dir, output_filename)
            
            with open(output_path, 'w') as f:
                f.write(f"{final_header}\n{formatted_seq}\n")
                
            print(f"Successfully saved to: {output_path}")
            
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print(f"Error: UniProt ID '{uniprot_id}' not found.", file=sys.stderr)
        else:
            print(f"HTTP Error: {e.code} - {e.reason}", file=sys.stderr)
    except Exception as e:
        print(f"An error occurred: {e}", file=sys.stderr)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch FASTA sequence from UniProt by ID.")
    parser.add_argument("uniprot_id", help="The UniProt ID (e.g., P40692)")
    parser.add_argument("--start", type=int, help="Start residue (1-based, inclusive)", default=None)
    parser.add_argument("--end", type=int, help="End residue (1-based, inclusive)", default=None)
    parser.add_argument("--outdir", help="Output directory", default=".")
    
    args = parser.parse_args()
    
    # Validation: if one range parameter is provided, the other must be too
    if (args.start is not None and args.end is None) or (args.start is None and args.end is not None):
        print("Error: Both --start and --end must be provided to extract a fragment.", file=sys.stderr)
        sys.exit(1)
        
    fetch_uniprot_fasta(args.uniprot_id, args.start, args.end, args.outdir)
