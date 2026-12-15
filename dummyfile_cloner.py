import os

ammount = int(input("Please input the ammount of dummy files you want to add "))

desktop = os.path.join(os.path.expanduser("~"), "Desktop")



for i in range(ammount+1):
    filename = f"dummy_file_{i}.txt"
    file_path = os.path.join(desktop, filename)

    with open(file_path, "w") as file:
        pass
    print("added ", filename, " in desktop")