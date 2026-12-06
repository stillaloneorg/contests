import json
import sys
with open(sys.argv[2], "w") as output:
    json.dump([], output)
