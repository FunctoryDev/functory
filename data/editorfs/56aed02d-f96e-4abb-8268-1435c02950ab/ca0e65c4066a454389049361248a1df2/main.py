# New Python file

def main(name: str = "world", into:int=2):
  print("into * 2 =", str(into*2))
  print("Hello", name)
  return {"greeted": name,
         "into": into}
