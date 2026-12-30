
import pandas as pd

path = r"C:\Users\ABHAY\Downloads\Disease and symptoms dataset.csv"

columns = ["diseases", "regurgitation", "regurgitation.1"]

same = 0
different = 0
missing_mismatch = 0
total = 0

for chunk in pd.read_csv(path, usecols=columns, chunksize=10000):
    first = chunk["regurgitation"]
    second = chunk["regurgitation.1"]

    both_present = first.notna() & second.notna()

    same += int((first[both_present] == second[both_present]).sum())
    different += int((first[both_present] != second[both_present]).sum())

    missing_mismatch += int((first.isna() != second.isna()).sum())
    total += len(chunk)

print("Total rows:", total)
print("Matching values:", same)
print("Different values:", different)
print("Missingness mismatches:", missing_mismatch)
