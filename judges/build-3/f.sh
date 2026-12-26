f () 
{ 
    cut -c1-560 | grep -v "did you\|\"Second\"$\|next: \|fixed:\|stderr by\|^built\|^ *$\|^fetch" | sed -E 's/docs.notes.*and pub/.. pub/; s/\[[^]]*\]//; s/, in scope.*//'
}
