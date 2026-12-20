import pandas as pd

from app.services.payees import extract_payee, summarise_payees

# Reading a name out of a narration
assert extract_payee("UPI/DR/635055947224/Swiggy L/UTIB/swiggyupi@axb/Pa") == "Swiggy L"
assert extract_payee("UPI/CR/625750937304/RAHUL K/PUNB/rahul@axl/P") == "RAHUL K"
assert extract_payee("BILLPAY/ACT FIBERNET/448403967001") == "BILLPAY ACT FIBERNET"
assert extract_payee("  NEFT   CR-ACME  SALARY ") == "NEFT CR-ACME SALARY"
assert extract_payee("") == ""
print("extract_payee: PASSED")

# Grouping: the same person in different letter case counts once
rows = pd.DataFrame({
    "description": [
        "UPI/DR/1/RAHUL K/PUNB/a@x/P", "UPI/DR/2/Rahul K/PUNB/a@x/P", "UPI/DR/3/ANITA S/SBIN/b@y/P",
        "UPI/DR/4/CAFE ONE/UTIB/c@z/P",
    ],
    "amount": [-100.0, -250.0, -400.0, -50.0],
})
summary = summarise_payees(rows)
print(summary)
assert summary["payments"] == 4 and summary["total"] == 800.0
assert [p["times"] for p in summary["payees"]] == [1, 2, 1]
assert summary["payees"][0]["payee"] == "ANITA S" and summary["payees"][0]["total"] == 400.0
assert summary["payees"][1]["total"] == 350.0
assert summarise_payees(rows.iloc[0:0])["payees"] == []

# More than the top 8 payees: the rest are summed up
many = pd.DataFrame({
    "description": [f"UPI/DR/{i}/PERSON {i}/BANK/h@x/P" for i in range(12)],
    "amount": [-(i + 1) * 10.0 for i in range(12)],
})
big = summarise_payees(many)
assert len(big["payees"]) == 8 and big["more_payees"] == 4
assert big["more_total"] == 10 + 20 + 30 + 40
print("summarise_payees: PASSED")