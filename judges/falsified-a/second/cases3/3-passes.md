# Merging

Git opens a conflict with this line:

<<<<<<< HEAD

and closes it with this one:

>>>>>>> side

Whole, then one nested in another:

```
<<<<<<< HEAD
a
=======
b
>>>>>>> side

<<<<<<< HEAD
a
=======
<<<<<<< x
b
=======
c
>>>>>>> y
>>>>>>> side
```
